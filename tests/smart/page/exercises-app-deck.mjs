// SPDX-License-Identifier: GPL-3.0-or-later
/* A DECK AND ITS EXERCISES ON A DEVICE (static/appdeck.js, exform.js's device layer; docs/app-ui.md, "The exercise form and
   the deck pages (3C)"), by touch: the deck, the picker and the form in every form of the device, a card made with a
   picture and a recording, what is half written, the select mode, a chain of exercises, the bin, studying and cramming.
   Scenes: scenes/exercises-decks.py. */
import { page } from '../stage.mjs';

const at = (scene, form = 'phone') => ({scene: 'exercises/app: ' + scene, form, open: true});
const DRAWN = '[aria-hidden=true], .dk-keybar[hidden], .ad-pv, .exa-preview .exercise';
const api = (t, deck = t.notes.deck) => '/exercises/api/decks/' + deck;
const items = async (t, deck) => (await t.get(api(t, deck))).items || [];
const newKey = t => '/__drafts/' + encodeURIComponent('exercise:' + t.notes.deck + ':new');
const draft = async (t, key = newKey(t)) => ((await t.get(key)).draft || {value: null}).value;
const row = n => `#ad-rows > li:nth-child(${n})`;
const TOP = '.exa-sheet.dk-in';
/* a field of the form on top, by its label: given an id to be typed in */
async function field(t, label) {
  return '#' + await t.see(label => { const sh = [...document.querySelectorAll('.exa-sheet.dk-in')].pop();
    const l = [...sh.querySelectorAll('.ex-author-field')].find(x => { const n = x.querySelector('.exa-labeltext') || x.querySelector(':scope > span'); return n && n.textContent.trim() === label; });
    const f = l.querySelector('textarea, input[type=text]'); return f.id || (f.id = 'the-' + label.replace(/\W/g, '')); }, label);
}
/* a button by its words */
const called = async (t, sel, words) => '#' + await t.see(([sel, words]) => { const b = [...document.querySelectorAll(sel)].find(b => b.textContent === words); return b.id || (b.id = 'pressed-' + Array.from(words, c => c.codePointAt(0)).join('')); }, [sel, words]);
async function form(t, type) { await t.press('#ad-add'); await t.press(`.exa-tile[data-type="${type}"]`); }
/* everything that can be pressed is on the screen from side to side, in a finger's size */
async function fits(t, scope, what) {
  const off = await t.see(([scope, but]) => [...document.querySelectorAll(scope + ' :is(a[href],button,input,select,textarea)')].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden' && !e.closest(but + ', .dk-keybar-row'))
    .map(e => [e.id || e.className || e.tagName, e.getBoundingClientRect()]).filter(([, r]) => r.left < -1 || r.right > innerWidth + 1).map(([n, r]) => `${n} ${Math.round(r.left)}-${Math.round(r.right)} of ${innerWidth}`), [scope, DRAWN]);
  t.eq({sideways: Math.max(0, await t.sideways() - 1), off, small: await t.small(scope, DRAWN)}, {sideways: 0, off: [], small: []}, what + ': nothing past the screen\'s sides, every button a finger\'s size');
}
const ticked = t => t.see(() => [...document.querySelectorAll('#ad-rows > li')].map(l => l.classList.contains('dk-chosen') ? 1 : 0).join(''));
const chooses = t => t.see(() => document.querySelector('#ad-rows').classList.contains('dk-selecting'));

/* ---------------- the five forms */
for (const f of ['phone', 'phone-sideways', 'split', 'tablet', 'tablet-sideways']) {
  const T = f + ': ', side = f === 'tablet-sideways', above = f === 'tablet' || f === 'split';
  page(`the deck, ${f}`, at('a deck', f), async t => {
    const r = await t.see(() => { const a = document.querySelector('#ad-add'), b = a.getBoundingClientRect();
      return {rows: [...document.querySelectorAll('#ad-rows > li')].map(li => li.getBoundingClientRect().height), add: [a.textContent.trim(), a.getAttribute('aria-label'), !!a.closest('.dk-bar'), getComputedStyle(a).position], h: b.height,
        low: innerHeight - b.bottom, form: document.documentElement.getAttribute('data-form')}; });
    t.ok(r.rows.length === 7 && Math.min(...r.rows) >= 71.5, T + 'a row for each exercise, 72 px at least', r.rows);
    if (r.form === 'medium' || r.form === 'wide') t.ok(r.add[0] === '+ Add an exercise' && r.add[2] && r.add[3] === 'static' && r.h >= 47.5, T + '"+ Add an exercise" stands in the bar', r);
    else t.ok(r.add[0] === '+ Add' && r.add[1] === 'Add an exercise' && !r.add[2] && r.h >= 55.5 && r.low < 100, T + '"+ Add" floats low, 56 px, named "Add an exercise"', r);
    await fits(t, 'body', T + 'the deck');
    await t.press('#ad-deckmore');
    await fits(t, '.ad-decksheet.dk-in', T + 'the deck\'s ⋯');
  });
  page(`the exercise form, ${f}`, at('a deck', f), async t => {
    await t.press('#ad-add');
    await fits(t, '.exa-pickersheet.dk-in', T + 'the kinds of exercise');
    await t.press('.exa-tile[data-type="flashcard:vocab"]');
    await fits(t, TOP, T + 'the form');
    const l = await t.see(() => { const box = s => { const r = document.querySelector(s).getBoundingClientRect(); return {l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), b: Math.round(r.bottom)}; };
      return {w: innerWidth, h: innerHeight, sheet: box('.exa-sheet.dk-in'), fields: box('.exa-sheet [data-pane=a]'), pv: box('.exa-sheet [data-pane=b]'), shown: [...document.querySelectorAll('.exa-sheet [data-pane]')].filter(p => p.getClientRects().length).length}; });
    const whole = l.sheet.l === 0 && l.sheet.t === 0 && l.sheet.r === l.w && l.sheet.b === l.h;
    if (side) t.ok(l.sheet.l > 40 && Math.abs(l.sheet.r - l.sheet.l - Math.min(1140, l.w * 0.9)) < 2 && l.pv.l >= l.fields.r && l.shown === 2, T + 'the form at the side, its preview beside it, a strip of the deck left', l);
    else if (above) t.ok(l.shown === 2 && l.pv.b <= l.fields.t + 1 && l.pv.b - l.pv.t <= l.h / 3 + 2, T + 'the preview above the form, a third of the height at most', l);
    else t.ok(whole && l.shown === 1, T + 'the form takes the whole window, its preview behind a button', l);
    const m = await field(t, 'Meaning');
    await t.press(m);
    await t.keyboard(true);
    const k = await t.see(m => { const r = document.querySelector(m).getBoundingClientRect(), s = document.querySelector('.exa-sheet.dk-in').getBoundingClientRect(), bar = [...document.querySelectorAll('.dk-keybar')].find(x => !x.hidden);
      return {field: [r.top, r.bottom], sheet: [s.top, s.bottom], bar: bar ? bar.getBoundingClientRect().top : -1, h: innerHeight, typing: document.activeElement === document.querySelector(m), pv: document.querySelector('.exa-sheet [data-pane=b]').getBoundingClientRect().height}; }, m);
    t.ok(k.typing && k.bar > 0 && k.field[0] >= k.sheet[0] - 1 && k.field[0] < k.bar - 20 && Math.abs(k.sheet[1] - k.h) < 2, T + 'with the keyboard up the field is seen above the row of inserts', k);
    if (above) t.ok(k.pv <= 49, T + 'the preview folds to its title while typing', k.pv);
    await t.keyboard(false);
    await t.back();
    t.eq([await t.count('.exa-sheet'), await t.see(() => location.pathname)], [0, '/exercises/deck/' + t.notes.deck + '/'], T + 'back closes the form, the deck under it');
  });
  page(`studying, ${f}`, at('a deck, studying', f), async t => {
    t.eq(await seen(t, '#study-stage'), '', T + 'studying, the card is on the screen with its words');
    await t.press('#btn-show');
    t.eq(await seen(t, '#study-stage'), '', T + 'its answer shown, the card is still on the screen');
    t.has(await t.text('#study-stage'), 'a soldier of high rank', T + 'and the answer is on it');
    await t.press('#rating-bar [data-rating=good]');
    t.eq([await seen(t, '#study-stage'), /Which article/.test(await t.text('#study-stage'))], ['', true], T + 'graded, the next exercise is on the screen');
    await t.press('#study-stage .ex-option:nth-of-type(2)');
    await t.press('#btn-check');
    t.eq(await seen(t, '#study-stage'), '', T + 'checked, the exercise is still on the screen');
  });
  page(`cramming, ${f}`, at('a deck, cramming', f), async t => {
    t.eq(await seen(t, '#cram-stage'), '', T + 'cramming, the card is on the screen with its words');
    await t.press('#cram-show');
    t.eq(await seen(t, '#cram-stage'), '', T + 'cramming, its answer shown, the card is still on the screen');
  });
}
/* '' when the card is on the screen, across its width and half its height, and its first words are what a finger would touch */
const seen = (t, sel) => t.see(sel => {
  const c = document.querySelector(sel), r = c.getBoundingClientRect(), H = innerHeight;
  if (r.left < -1 || r.right > innerWidth + 1 || Math.min(r.bottom, H) - Math.max(r.top, 0) < Math.min(r.height, H / 2) - 1 || !r.height) return `the card at ${Math.round(r.top)}-${Math.round(r.bottom)} of ${H}`;
  const w = document.createTreeWalker(c, NodeFilter.SHOW_TEXT);
  for (let n; (n = w.nextNode());) {
    const g = document.createRange(); g.selectNodeContents(n);
    const b = n.textContent.trim() && [...g.getClientRects()].find(q => q.width > 2 && q.height > 2);
    if (!b) continue;
    const e = document.elementFromPoint(b.left + Math.min(b.width, 40) / 2, b.top + b.height / 2);
    return e && c.contains(e) && +getComputedStyle(n.parentElement).opacity > 0 ? '' : `“${n.textContent.trim().slice(0, 30)}” under ${e ? e.tagName + '.' + e.className : 'nothing'}`;
  }
  return 'no words';
}, sel);
page('cramming a choice', at('a deck of one choice, cramming'), async t => {
  await t.press('#cram-stage .ex-option:nth-of-type(2)');
  await t.press('#cram-check');
  t.eq([await seen(t, '#cram-stage'), await t.shown('#cram-next')], ['', true], 'a choice crammed and checked is still on the screen, with the way on');
});

/* ---------------- the deck's words and colours */
page('the counts in words', at('the decks'), async t => {
  t.has(await t.text('.dk-study'), /7 new\s*·\s*0 learning\s*·\s*0 due$/, 'the decks say what there is to study in words');
  await t.open('/exercises/deck/' + t.notes.deck + '/');
  t.eq([await t.text('#ad-counts'), await t.text('#ad-due')], ['7 exercises · 0 learnt', 'To study now: 7 new · 0 learning · 0 due'], 'and so does the deck');
  await t.press('#ad-deckmore');
  t.eq(await t.shown('#ad-rmdeck'), true, 'the deck\'s ⋯ says where it is, and takes it off this device');
  await t.press('#ad-options');
  t.eq([/Anki/.test(await t.text('.ad-options')), /schedules/.test(await t.text('.ad-options'))], [false, true], 'its Options speak of the schedule, and of no program a device does not have');
});
for (const theme of ['light', 'dark', 'sepia'])
  page('the exercise rows in the ' + theme, {...at('a deck'), storage: {parseh_theme: theme}}, async t => {
    const c = await t.see(() => { const r = document.querySelector('.ad-row'), css = e => getComputedStyle(e), n = s => s.match(/[\d.]+/g).slice(0, 3).map(Number);
      const lum = s => { const [r, g, b] = n(s).map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
      const k = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); }, bg = css(r).backgroundColor;
      return {theme: document.body.dataset.theme || '', words: k(css(r.querySelector('.ad-exc')).color, bg), line: k(css(r.querySelector('.ad-meta')).color, bg)}; });
    t.ok(c.words >= 4.5 && c.line >= 4.5 && (c.theme || 'light') === theme, theme + ': a row\'s words and its line are read easily (4.5:1)', c);
  });

/* ---------------- a card made on the device */
page('a card with a picture and a recording', {...at('a deck'), allow: ['microphone']}, async t => {
  await t.press('#ad-add');
  t.eq(await t.see(() => [document.querySelector('.exa-picker > :first-child').id, ...[...document.querySelectorAll('.exa-group h3')].map(h => h.textContent)]), ['exa-paste', 'Cards', 'Choose', 'Put in order', 'Match', 'A chain'], 'Paste comes first, then the five groups');
  t.eq(await t.texts('.exa-tile[data-type^=flashcard] b'), ['Vocabulary card', 'Opposites card', 'Two-field card'], 'the cards are named for what they are');
  await t.press('.exa-tile[data-type="flashcard:vocab"]');
  t.has(await t.text(TOP + ' .dk-sheet-head'), 'New: Vocabulary card', 'and so is the form');
  await t.type(await field(t, 'Word or expression'), 'lantern');
  await t.type(await field(t, 'Meaning'), 'a light in a case');
  t.app.files = [t.picture('lamp.png', 'lib/icons/apple-touch-icon.png')];
  await t.press(TOP + ' .exa-slot[data-kind=image] .dk-slot-pick');
  t.eq(await t.attr(TOP + ' .exa-slot[data-kind=image]', 'data-state'), 'filled', 'a picture chosen fills its slot');
  await t.press(TOP + ' .exa-slot[data-kind=audio] .dk-slot-rec');
  await t.press('[data-dk=rec]', {settle: false});
  await t.move(2000);
  await t.press('[data-dk=rec]');
  await t.press('[data-dk=use]');
  t.eq(await t.attr(TOP + ' .exa-slot[data-kind=audio]', 'data-state'), 'filled', 'a recording made fills its own');
  await fits(t, TOP, 'the form with its slots filled');
  await t.press('#exa-preview-btn');
  t.eq([await t.shown('.exa-fields'), /lantern/.test(await t.text('.exa-preview .ex-form-preview'))], [false, true], 'Preview puts the card as the learner sees it in the form\'s place');
  await t.back();
  t.eq([await t.shown('.exa-fields'), await t.shown('.exa-preview')], [true, false], 'back returns to the fields, the form open');
  await t.press(TOP + ' .exa-save');
  const all = await items(t), md = (all.find(i => /lantern/.test(i.markdown)) || {markdown: ''}).markdown;
  t.eq([all.length, await t.count('#ad-rows > li')], [8, 8], 'the card is in the deck, and in its list');
  t.has(md, /images\/[^\s)]+\.png[\s\S]*audio\/[^\s)]+\.webm/, 'with its picture and its recording as the device made it');
  const names = ['images', 'audio'].map(k => (new RegExp(k + '/[^\\s)]+').exec(md) || ['missing'])[0]);
  t.eq(await t.see(async ([deck, names]) => Promise.all(names.map(async n => (await fetch(`/exercises/media/${deck}/${n}`)).status)), [t.notes.deck, names]), [200, 200], 'and both files are kept in the deck');
  t.eq(await draft(t), null, 'nothing is left half written once it is added');
});
page('an exercise changed', at('a deck'), async t => {
  await t.press(row(1));
  t.eq([await t.shown('#ad-rows'), await t.shown('#ad-edit'), /knight/.test(await t.text('.ad-pv .exercise'))], [false, true, true], 'on a phone the exercise takes the list\'s place, drawn, with Edit');
  await fits(t, '#ad-one', 'one exercise');
  await t.press('#ad-edit');
  await t.fill(await field(t, 'Meaning'), 'a horseman in armour');
  await t.press(TOP + ' .exa-save');
  const all = await items(t);
  t.eq([all.length, /meaning: a horseman in armour/.test(all[0].markdown)], [7, true], 'an edit made on the device is in the deck');
  t.has(await t.text('.ad-pv'), 'a horseman in armour', 'and the exercise is drawn as it now is');
  await t.press('#ad-onemore');
  await t.press('#ad-dup');
  t.eq((await items(t)).length, 8, 'Duplicate adds a second one');
  await t.back();
  t.eq([await t.shown('#ad-rows'), await t.see(() => location.pathname)], [true, '/exercises/deck/' + t.notes.deck + '/'], 'back returns to the list');
});
page('an exercise beside the list', at('a deck', 'tablet-sideways'), async t => {
  await t.press(row(2));
  const two = await t.see(() => { const [a, b] = ['a', 'b'].map(p => document.querySelector(`#ad-panes [data-pane=${p}]`).getBoundingClientRect()); return [a.width > 300, b.width > 300, a.right <= b.left + 1]; });
  t.eq([...two, await t.see(() => [...document.querySelectorAll('.ad-now')].map(e => [...e.parentElement.children].indexOf(e))), await t.shown('#ad-edit')], [true, true, true, [1], true], 'on a tablet sideways the exercise stands beside the list, its row marked');
});
page('every kind of exercise opens in the form', at('a deck'), async t => {
  await t.press('#ad-add');
  const types = await t.see(() => [...document.querySelectorAll('.exa-tile[data-type]')].map(b => b.dataset.type));
  await t.back();
  const bad = [];
  for (const type of types) {
    await form(t, type);
    const small = await t.small(TOP, DRAWN), nameless = await t.see(NAMELESS);
    if (!await t.shown(TOP + ' .ex-form-body') || !await t.shown(TOP + ' .exa-save') || small.length || nameless.length) bad.push([type, small, nameless]);
    await t.back();
  }
  t.eq([types.length, bad], [17, []], 'each of them opens, its buttons a finger\'s size, its fields named for a screen reader');
});
const NAMELESS = () => [...document.querySelectorAll('.exa-sheet.dk-in :is(textarea, input[type=text], select), .modal-overlay :is(textarea, select)')].filter(f => {
  if (f.getAttribute('aria-label') || f.getAttribute('aria-labelledby') || f.id && document.querySelector('label[for="' + f.id + '"]')) return false;
  const l = f.closest('label');
  return !l || ![...l.childNodes].filter(n => n !== f && !(n.nodeType === 1 && n.matches('button, details, small'))).map(n => n.textContent).join('').trim();
}).map(f => f.className || f.tagName);

/* ---------------- what is half written */
page('an exercise half written', at('a deck'), async t => {
  await form(t, 'match-translations');
  await t.type(TOP + ' .ex-form-list textarea', 'house');
  await t.move(1000);
  const d = await draft(t);
  t.ok(d && /house/.test(d.source) && d.open === true, 'what is typed is kept a moment after', d);
  await t.reload();
  const first = () => t.see(() => (document.querySelector('.exa-sheet.dk-in .ex-form-list textarea') || {}).value);
  t.eq(await first(), 'house', 'the page closed by the device: the form opens again by itself, as it was');
  await t.back();
  t.eq([await t.count('.exa-sheet'), await t.count('.dk-dialog'), await t.count('.ad-halfway')], [0, 0, 1], 'back closes the form with no question, and the deck shows what is half written');
  t.has(await t.text('.ad-halfway'), /An exercise you were writing[\s\S]*Match translations/, 'and says what it is');
  const kept = await draft(t);
  t.ok(kept && kept.open === false && /house/.test(kept.source), 'it is kept, and will not open by itself', kept);
  await t.press('.ad-hw-go');
  t.eq(await first(), 'house', 'Continue opens the form with what was typed');
  await t.press(TOP + ' .dk-x');
  t.eq([await t.count('.exa-sheet'), await t.count('.ad-halfway')], [0, 1], '× closes it and keeps it too');
  await t.press('.ad-hw-drop');
  await t.press('.dk-dialog.dk-in .dk-primary');
  t.eq([await t.count('.ad-halfway'), await draft(t)], [0, null], 'Discard, asked first, takes it away');
  await t.press('#ad-add');
  await t.back();
  t.eq([await t.count('.exa-pickersheet'), await t.see(() => location.pathname)], [0, '/exercises/deck/' + t.notes.deck + '/'], 'back closes the kinds of exercise, the deck stays');
});

/* ---------------- several at once */
page('choosing exercises', at('a deck'), async t => {
  await t.press('#ad-select');
  const bar = () => t.see(() => { const b = [...document.querySelectorAll('.dk-actionbar')].find(x => !x.hidden), kids = [...b.children].filter(c => !c.hidden && c.getClientRects().length), r = kids.map(c => c.getBoundingClientRect()), mid = q => q.top + q.height / 2;
    return {first: kids[0].getAttribute('data-dk'), row: r.every(q => Math.abs(mid(q) - mid(r[0])) < 20), cut: kids.filter((c, i) => c.scrollWidth > c.clientWidth + 1 || r[i].right > innerWidth || i && r[i].left < r[i - 1].right - 0.5).map(c => c.textContent),
      live: [...b.querySelectorAll('[data-dk=selact]')].filter(c => !c.hidden && !c.disabled).length, cram: document.querySelector('#ad-sel-cram').classList.contains('dk-primary')}; });
  t.eq(await bar(), {first: 'seldone', row: true, cut: [], live: 0, cram: false}, 'the bar starts with Done, in one row with nothing cut, and with nothing chosen nothing can be done');
  await t.press(row(1));
  await t.press(row(4));
  const b = await bar();
  t.ok(b.live > 0 && b.cram, 'with something chosen the actions are live, Cram first among them', b);
  await t.press('[data-dk=selmore]');
  await fits(t, '.dk-selmore-sheet.dk-in', 'the bar\'s More');
  await t.press('#dk-sel-range');
  t.eq(await ticked(t), '1111000', 'More chooses everything between the first and the last');
  await fits(t, 'body', 'choosing');
  await t.back();
  t.eq([await chooses(t), await ticked(t)], [false, '0000000'], 'back leaves the choosing');
  await t.hold(row(2));
  t.eq([await chooses(t), await ticked(t)], [true, '0100000'], 'a row held is chosen');
  await t.hold(row(5));
  t.eq(await ticked(t), '0111100', 'and a second one held chooses all between');
});
page('exercises moved and copied to another deck', at('a deck'), async t => {
  await t.hold(row(2));
  await t.press(row(3));
  const picked = (await items(t)).filter(i => t.notes['deck-ids'].slice(1, 3).includes(i.id)).map(i => i.excerpt);
  await t.press('#ad-sel-move');
  await fits(t, '.ad-todeck.dk-in', 'Move to…');
  await t.press('#ad-newdeck');
  await t.type('.dk-dialog.dk-in input', 'Moved here');
  await t.press('.dk-dialog.dk-in .dk-primary');
  const there = 'english/moved-here', words = l => l.map(i => i.excerpt);
  t.eq([words(await items(t, there)).sort(), (await items(t)).length, await t.count('#ad-rows > li')], [picked.sort(), 5, 5], 'moved into a new deck, and gone from this one');
  await t.press(row(1));
  await t.press('#ad-onemore');
  await fits(t, '.ad-onemore-sheet.dk-in', 'the exercise\'s More');
  await t.press('#ad-onecopy');
  await t.press(`.ad-todeck.dk-in [data-path="${there}"]`);
  t.eq([(await items(t, there)).length, (await items(t)).length, words(await items(t, there)).some(w => /knight/.test(w))], [3, 5, true], 'one copied is in both');
});
page('a chain made of chosen exercises', at('a deck'), async t => {
  await t.hold(row(2));
  await t.press(row(3));
  await t.press('[data-dk=selmore]');
  await t.press('#ad-sel-chain');
  const words = () => t.texts('.ex-step-row .ex-step-words'), was = await words();
  const s = await t.see(() => { const r = document.querySelector('.ex-step-row:nth-child(2)'), size = q => { const b = r.querySelector(q).getBoundingClientRect(); return b.width >= 47.5 && b.height >= 47.5; };
    return [size('.ex-step-up'), size('.ex-step-toggle'), r.querySelectorAll('.ex-step-grip').length && !!r.querySelector('.ex-step-grip').getClientRects().length, !!r.querySelector('.ex-step-pick').getClientRects().length]; });
  t.eq(s, [true, true, false, false], 'a step has its arrows and its ⋯ for a finger, and no grip and no tick');
  await t.press('.ex-step-row:nth-child(2) .ex-step-toggle');
  await fits(t, '.exa-stepmenu.dk-in', 'the step\'s ⋯');
  await t.press('#exa-step-place');
  await t.fill('.dk-dialog.dk-in input', '1');
  await t.press('.dk-dialog.dk-in .dk-primary');
  t.eq(await words(), [was[1], was[0]], 'Move to place… 1 puts the second step first');
  await t.press(TOP + ' .exa-save');
  const chain = (await items(t)).find(i => i.steps === 2);
  t.ok(chain && chain.markdown.indexOf('fill-blanks') < chain.markdown.indexOf('single-choice') && chain.markdown.includes('single-choice'), 'the chain is in the deck, its steps in that order', chain && chain.markdown);
});
page('a step half written', at('a deck'), async t => {
  await t.hold(row(2));
  await t.press(row(3));
  await t.press('[data-dk=selmore]');
  await t.press('#ad-sel-chain');
  await t.press('.ex-step-row:nth-child(1) .ex-step-toggle');
  await t.press('#exa-step-edit');
  const STEP = '.exa-stepsheet.dk-in';
  await t.type(await field(t, 'Prompt shown to the learner'), ' STEPWORD');
  await t.move(1000);
  const cut = t.holdAnswer(/PUT \/__drafts/, {lose: 'before'});           // the device ends the page: nothing more is sent
  await t.reload();
  await cut.go();
  const inIt = () => t.see(s => [...document.querySelectorAll(s + ' :is(textarea, input[type=text])')].map(x => x.value).join(' '), STEP);
  t.has(await inIt(), 'STEPWORD', 'the page closed by the device: the step opens again as it was, its last words in it');
  t.eq(await t.count('.exa-sheet.dk-in'), 2, 'over the chain it is a step of');
  await t.press(STEP + ' .exa-save');
  t.has((await t.texts('.ex-step-row .ex-step-words'))[0], 'STEPWORD', 'Save step puts it in the chain');
  await t.back();
  t.eq([(await t.get('/__drafts')).drafts.map(d => d.key).filter(k => /^(exercise|rec):/.test(k)), await t.count('.ad-halfway')], [['exercise:' + t.notes.deck + ':new'], 1], 'the step leaves nothing half written of its own: the deck shows the chain');
});

/* ---------------- LaTeX, a photograph, the notch */
page('a LaTeX drawing in a card', at('a deck'), async t => {
  await form(t, 'flashcard:jolly');
  await t.press(TOP + ' textarea.ex-jolly-text');
  await t.keyboard(true);
  await t.type(null, '::::latex\n\\fbox{drawn}\n::::');
  const sides = await t.see(s => [...document.querySelectorAll(s + ' textarea.ex-jolly-text')].map((x, i) => x.id = 'side-' + i), TOP);
  for (const id of sides.slice(1)) await t.type('#' + id, 'Another side');
  await t.press('#side-0');
  await t.move(500);
  t.has(await t.text('.exa-latexnote'), /A device cannot draw it, and no computer is paired/, 'the field says a device cannot draw it, and that no computer is paired');
  t.eq(await t.see(() => [...document.querySelectorAll('.dk-keybar:not([hidden]) .dk-keybar-row:not([hidden]) > button, .dk-keybar:not([hidden]) > button')].filter(b => !b.hidden).map(b => b.textContent)), ['∑', 'Pictogram', '[ ]{tl}', '==', 'Picture', 'Record', 'More'], 'the row of inserts has the maths, a pictogram, the mark, a picture and a recording');
  await t.press('.dk-keybar:not([hidden]) [data-dk=more]');
  await t.press(await called(t, '.dk-sheet.dk-in .dk-btn', 'LaTeX drawing…'));
  t.eq([await t.shown('.latex-overlay .lx-src'), await t.shown('.latex-overlay .lx-theme'), await t.see(NAMELESS)], [true, true, []], 'LaTeX drawing… in its More opens the source and its theme');
  await t.back();
  t.eq([await t.count('.latex-overlay'), await t.count(TOP)], [0, 1], 'back closes that first, the form stays');
  await t.press(TOP + ' textarea.ex-jolly-text');
  await t.press(await called(t, '.dk-keybar:not([hidden]) .dk-btn', '∑'));
  t.eq([await t.shown('textarea.mathbox'), await t.see(NAMELESS)], [true, []], 'the maths opens over the form, its field named for a screen reader');
  await t.back();
  await t.keyboard(false);
  await t.press('#exa-preview-btn');
  t.eq([await t.count('.exa-preview .latex-fail'), await t.count('.exa-preview [data-latex-lend]'), /this computer/.test(await t.text('.exa-preview'))], [1, 0, false], 'its preview frames the drawing\'s text, with no button that could not work, and never says "this computer"');
});
page('a photograph taken', at('a deck'), async t => {
  await form(t, 'flashcard:vocab');
  const photo = await t.see(() => new Promise(done => { const c = document.createElement('canvas'); c.width = 4000; c.height = 3000; const x = c.getContext('2d'); x.fillStyle = '#a63'; x.fillRect(300, 200, 3000, 2000);
    c.toBlob(b => { const r = new FileReader(); r.onload = () => done(r.result.split(',')[1]); r.readAsDataURL(b); }, 'image/jpeg', 0.9); }));
  t.app.files = [{name: 'camera.jpg', type: 'image/jpeg', data: photo}];
  await t.press(TOP + ' .exa-slot[data-kind=image] .dk-slot-take');
  const kept = await t.see(async deck => { const p = /images\/[^\s)"]+/.exec([...document.querySelectorAll('.exa-sheet .exa-pathfield input')].map(i => i.value).join(' ')), b = new Uint8Array(await (await fetch(`/exercises/media/${deck}/${p[0]}`)).arrayBuffer());
    let s = ''; for (const c of b) s += String.fromCharCode(c); return btoa(s); }, t.notes.deck);
  t.ok(kept.length > 30000 && kept === photo, 'a photograph of 4000 × 3000 is kept byte for byte as the camera made it', [kept.length, photo.length]);
});
page('the drawn exercise\'s own buttons', at('a deck'), async t => {
  const small = {}, seen = [];
  for (const n of [1, 2, 3, 4, 5, 6]) {
    await t.press(row(n));
    small[n] = await t.small('.ad-pv .exercise', '.ex-bank');
    seen.push(await t.count('.ad-pv .exercise button') > 0);
    await t.back();
  }
  t.eq([small, seen.filter(Boolean).length >= 5], [{1: [], 2: [], 3: [], 4: [], 5: [], 6: []}, true], 'in the deck\'s own look at an exercise they are a finger\'s size');
  await form(t, 'single-choice');
  await t.press('#exa-preview-btn');
  t.eq([await t.small('.exa-preview .exercise'), await t.count('.exa-preview .exercise button') > 0], [[], true], 'and in the form\'s preview');
});
page('the form beside a notch', at('a deck', 'phone-sideways'), async t => {
  await t.see(() => document.documentElement.style.setProperty('--app-inset-left', '44px'));
  await form(t, 'flashcard:vocab');
  t.eq(await t.see(() => ['.dk-sheet-head h2', '.dk-sheet-body textarea, .exa-sheet.dk-in .dk-sheet-body input[type=text]', '.dk-sheet-foot button'].map(s => [...document.querySelectorAll('.exa-sheet.dk-in ' + s)].find(x => x.getClientRects().length).getBoundingClientRect().left >= 44)), [true, true, true], 'the title, the fields and the button stand clear of it');
});

/* ---------------- the bin */
page('a deck deleted and put back', at('a deck'), async t => {
  await t.press('#ad-deckmore');
  await t.press('#ad-deldeck');
  t.has(await t.text('.dk-dialog.dk-in'), 'puts it back for 30 days', 'deleting says that it can be put back, and where');
  await t.press('.dk-dialog.dk-in .dk-primary');
  t.eq([await t.see(() => location.pathname), (await t.get('/exercises/api/decks')).decks.length], ['/exercises/', 0], 'the deck is gone, and the decks are shown');
  await t.open('/m/settings/holds/');
  await fits(t, 'body', 'what this device holds');
  await t.press('[data-putback]');
  t.eq([(await items(t)).map(i => i.id), await t.count('[data-putback]')], [t.notes['deck-ids'], 0], 'Put back brings it back whole');
});

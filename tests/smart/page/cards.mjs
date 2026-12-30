// SPDX-License-Identifier: GPL-3.0-or-later
/* A CARD MADE OF A WORD: the sheet of a book's reader and the sheet of a video's player, which are written twice and do the same
   (lib/tex2html.py, youtube/lib/player.js).  To Anki, to an exercise deck, or as markdown; with a recording cut by ear.  Nothing really
   plays here (scenes/cardkit-hands.mjs); the editor that cuts is page/cardkit.mjs's.  Scenes: scenes/cardkit.py. */
import { Buffer } from 'node:buffer';
import { page } from '../stage.mjs';
import { quiet } from '../scenes/cardkit-hands.mjs';

const BOOK = {name: 'a book', path: '/books/english/mini-en/reader/', kept: 'bk_card_target', lang: 'english', both: '⇆', media: '#audio', code: 'en',
  word: ['.p1 [data-c="4"] .wd', 2], says: 'wind', ref: '1.2', edges: ['4.65', '5.06'], play: '/books/english/mini-en/audio/part1.mp3',
  from: {title: 'The Clock and the Wind', book: '/books/english/mini-en', label: '1.2'}, other: [['.p1 [data-c="4"] .wd', 0], 'and'], chunk: ['.p1 [data-c="4"]', 'and the wind outside']};
const FILM = {name: 'a video', path: '/youtube/v/al-mercato-a1b2c3/', kept: 'yt_card_target', lang: 'italian', both: '⇄', media: '#film', code: 'it',
  word: ['.seg[data-i="3"] .w[data-j="1"] .wd', 1], says: 'chilo', ref: '0:15', edges: ['17.62', '18.83'], play: '/youtube/videos/italian/al-mercato-a1b2c3/media.mp4',
  from: {video: 'al-mercato-a1b2c3', title: 'Italian at the market: a short dialogue for beginners'}, other: [['.seg[data-i="2"] .w[data-j="1"] .wd', 1], 'mele'], chunk: ['.seg[data-i="3"] .w[data-j="0"]', 'Sono due euro']};

const v = (t, s) => t.see(s => document.querySelector(s).value, s);
const drawn = (t, ...ss) => t.see(ss => ss.map(s => { const e = document.querySelector(s); return !!e && e.getClientRects().length > 0 && getComputedStyle(e).visibility === 'visible'; }), ss);
const stat = t => t.text('#astat'), button = t => t.text('#asavelab');
const picked = t => t.see(() => [...document.querySelectorAll('#atanki, #atdeck, #atmd')].filter(b => b.classList.contains('on')).map(b => b.id).join());
const options = t => t.see(() => [...document.querySelectorAll('#adeck option')].map(o => (o.selected ? '*' : '') + o.textContent));
const media = (t, P) => t.see(s => { const m = document.querySelector(s); return !m.paused; }, P.media);
const jolly = t => t.see(() => ['#ajfp', '#ajfs', '#ajbp', '#ajbs'].map(s => document.querySelector(s).value));
/* where the n-th of `sel` can be pressed */
async function spot(t, sel, n = 0) {
  return t.see(([s, n]) => { const e = document.querySelectorAll(s)[n], free = () => { const b = e.getBoundingClientRect(), x = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2); return x && (x === e || e.contains(x)); };
    for (const block of ['nearest', 'center', 'end', 'start']) if (!free()) e.scrollIntoView({block});     // (a video stays over its transcript)
    const b = e.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }, [sel, n]);
}
const over = async (t, sel) => { await t.page.mouse.move(2, 2); await t.page.mouse.move(...await spot(t, sel)); await t.settle(); };
/* a word pressed with Alt down: its sheet */
async function alt(t, [sel, n]) {
  const at = await spot(t, sel, n);
  await t.page.keyboard.down('Alt'); await t.page.mouse.click(...at); await t.page.keyboard.up('Alt'); await t.settle();
}
const open = async (t, P, more = {}) => { await t.open(P.path); await quiet(t); if (more.going) await t.see(s => { const m = document.querySelector(s); if (s === '#film') m.currentTime = 16.2; m.play(); }, P.media); await alt(t, more.word || P.word); };
const to = (t, where) => t.press({anki: '#atanki', deck: '#atdeck', md: '#atmd'}[where]);
/* the deck a card goes to: a new one, named */
const fresh = async (t, name) => { if ((await options(t)).length > 1) await t.choose('#adeck', ''); await t.fill('#adecknew', name); };
const edges = t => t.see(() => ['.e0', '.e1'].map(s => document.querySelector('.pc-cut ' + s).value));
/* cut as it opens, and used: the clip's name */
async function clip(t, {press} = {}) {
  await t.press('#asnd');
  if (press) await t.press(`.pc-cut [data-e="${press}"]`);
  await t.press('.pc-cut .pc-use');
  return (await t.text('#asndname')).split(' ')[0];
}
const forward = t => t.press('#adirfwd'), save = t => t.press('#asave'), shut = t => t.key('Escape');
/* what is copied: [[the words, as they are], ...] */
const copies = t => t.see(() => { window.__copied = []; window.__copy = Parseh.copy; Parseh.copy = (...a) => { __copied.push(a); return true; }; });
const copied = t => t.see(() => __copied.pop() || null);
const mp3 = tray => Object.keys(tray).filter(n => tray[n].there);
const deckOf = async (t, slug) => (await t.later('the decks'))[slug];
const reads = async (t, P, md) => { const r = await t.post('/clips/api/preview', {markdown: md, lang: P.code}); return r.ok && /class="ex-flashcard/.test(r.html) && !/ex-invalid/.test(r.html) ? r.html : 'NO CARD: ' + JSON.stringify(r); };
/* (a frame that runs no script: the stage's own is refused in it) */
const EXPECT = [/^logged: Blocked script execution in 'about:srcdoc'/];
const NONE = [/\/timings\.json$/, /waveform\.json$/];
const card = (name, P, fn, more = {}) => page(`${name}: ${P.name}`, {scene: 'cards', refusals: [...NONE, ...(more.refusals || [])], expect: EXPECT, ...more.opts}, t => fn(t, P));

for (const P of [BOOK, FILM]) {
  card('where a card goes', P, async (t, P) => {
    await open(t, P, {going: true});
    t.eq([await media(t, P), await v(t, '#afa'), await picked(t), await t.text('#ahtitle'), await button(t)], [false, P.says, 'atanki', 'anki card', 'save card'], 'a word pressed with Alt: what played stops, and its sheet is open, for Anki');
    const b = await t.box('#anki');
    t.ok(b.left >= 0 && b.top >= 0 && b.right <= b.W && b.bottom <= b.H + 1, 'whole on the screen', b);
    t.eq(await drawn(t, '#adecknew', '#akjolly', '#abuild', '#atagsrow', '#asndwhy'), [true, false, true, true, false], 'no deck yet, so a name is asked; it can be built and tagged, and is not a free card');
    await t.fill('#adecknew', 'Words::One');
    await to(t, 'deck');
    t.eq([await picked(t), await t.see(k => localStorage.getItem(k), P.kept), await options(t), await v(t, '#adecknew'), await t.text('#ahtitle'), await button(t)], ['atdeck', 'deck', ['*+ new deck…'], '', 'exercise card', 'add to deck'], 'an exercise deck: chosen and remembered, with a name of its own to give');
    t.eq(await drawn(t, '#adecknew', '#akjolly', '#abuild', '#atagsrow'), [true, true, false, false], 'a free card can be made, nothing is built or tagged');
    await t.fill('#adecknew', 'Two');
    await to(t, 'anki');
    t.eq(await v(t, '#adecknew'), 'Words::One', 'back to Anki: the name that was typed for it');
    await to(t, 'deck');
    t.eq(await v(t, '#adecknew'), 'Two', 'and to the deck, the deck\'s');
    await to(t, 'md');
    t.eq([await drawn(t, '#adeckrow', '#abuild'), await button(t), await t.text('#ahtitle')], [[false, false], 'copy markdown', 'card markdown'], 'markdown: no deck');
    await t.reload();
    await quiet(t);
    await alt(t, P.word);
    t.eq(await picked(t), 'atmd', 'the page opened again, it is where it was left');
  });

  card('a card to a deck, with its recording', P, async (t, P) => {
    await open(t, P, {going: true});
    await to(t, 'deck');
    await fresh(t, 'First deck');
    await t.press('#asnd');
    t.eq([await edges(t), await t.text('.pc-cut .who'), (await t.text('.pc-what')).trim(), await media(t, P), await t.see(() => new URL(document.querySelector('.pc-root .pc-play').src).pathname)], [P.edges, P.ref, P.says, false, P.play], 'its recording is cut where the word should be: its share of what is said there');
    await t.press('.pc-cut [data-e="s-"]');
    await t.press('.pc-cut .pc-use');
    const c = (await t.text('#asndname')).split(' ')[0], tray = await t.later('the tray');
    t.eq([mp3(tray), +(+P.edges[0] - tray[c].source.start).toFixed(2), await t.attr('#asndaudio', 'src'), await drawn(t, '#asndaudio', '#asndsides'), await t.see(() => document.querySelector('input[name=asndside]:checked').value)], [[c], 0.1, '/clips/media/' + c, [true, true], 'front'], 'used, it is on the card, on the side of its language');
    await forward(t);
    await save(t);
    const slug = P.lang + '/first-deck', d = await deckOf(t, slug), o = d.items[0].origin, link = `/exercises/deck/${slug}/`;
    t.eq([await stat(t), await t.attr('#astat a', 'href')], [`added ✓ — a vocabulary card for “${P.says}”, with its recording, to “First deck” — open the deck`, link], 'added: what went in, and a way to it');
    t.eq([d.items.length, d.audio, /\ntarget: \[(\S+)\]\{tl\}\n/.exec(d.items[0].markdown)[1], d.items[0].markdown.includes(`\nfront-audio: audio/${c}\n`)], [1, [c], P.says, true], 'the deck has the card and its recording');
    for (const [k, x] of Object.entries(P.from)) t.eq(o[k], x, `and where it comes from: ${k}`);
    t.has(o.url, P === BOOK ? /^\/books\/english\/mini-en\/reader\/#/ : /^\/youtube\/v\/al-mercato-a1b2c3\/#t=16$/, 'a way back to the place');
    await t.move(1300);
    t.eq([await drawn(t, '#anki'), await options(t)], [[true], ['*First deck (1 exercise)', '+ new deck…']], 'the sheet stays, on that deck');
    await shut(t);
    t.eq([await drawn(t, '#anki'), await media(t, P)], [[false], true], 'put away, what played plays on');
    await t.open(link);
    t.eq(await t.see(() => [...document.querySelectorAll('.dk-origin a, a.dk-made')].map(a => a.getAttribute('href'))), [o.url], 'the deck\'s page goes back to it');
    await t.press('.dk-origin a, a.dk-made');
    t.eq(await t.see(() => location.pathname + location.hash), o.url, 'and arrives');
    if (P === FILM) t.near(await t.see(() => document.querySelector('#film').currentTime), 16, 0.6, 'at its second');
  });

  card('the same card twice', P, async (t, P) => {
    await open(t, P);
    await to(t, 'deck');
    await fresh(t, 'Twice');
    await forward(t);
    await save(t);
    await shut(t);
    await alt(t, P.word);
    t.eq([await options(t), await drawn(t, '#asndprev')], [['*Twice (1 exercise)', '+ new deck…'], [false]], 'the next card: the same deck, and nothing left of the last');
    await forward(t);
    await save(t);
    const slug = P.lang + '/twice', n = async () => (await deckOf(t, slug)).items.length;
    t.eq([await stat(t), await button(t), await n()], ['this exercise is already in "Twice" — press “add it again” to add a second one', 'add it again', 1], 'it is there already: said, and nothing is added');
    await t.press('#akvocab');
    t.eq(await button(t), 'add to deck', 'something of the card changed, it is asked anew');
    await save(t);
    t.eq([await button(t), await n()], ['add it again', 1], 'and answered the same');
    await save(t);
    t.eq([await button(t), await n(), /^added ✓/.test(await stat(t))], ['add to deck', 2, true], 'pressed again, it is added twice');
  }, {refusals: [/\/items$/]});

  card('the recording lost before the card is added', P, async (t, P) => {
    await open(t, P);
    await to(t, 'deck');
    await fresh(t, 'Lost');
    const c = await clip(t);
    await t.later('the clips go');
    await forward(t);
    await save(t);
    await t.move(1500);
    t.ok((await stat(t)).startsWith('added ✓') && (await stat(t)).includes(`front-audio: audio/${c} is not among this deck's recordings`), 'the card is added, and what it lacks is said', await stat(t));
    t.eq(await drawn(t, '#anki', '#astat'), [true, true], 'on a sheet that stays for it to be read');
  });

  card('a sheet closed before the answer', P, async (t, P) => {
    await open(t, P);
    await to(t, 'deck');
    const c = await clip(t);
    await t.fill('#adecknew', 'Closed early');
    const h = t.holdAnswer(/POST \/exercises\/api\/decks$/);
    await t.press('#asave', {settle: false});
    await t.settle();
    t.eq(await stat(t), 'making the deck…', 'the deck is being made');
    await shut(t);
    await alt(t, P.other[0]);
    await h.go();
    const toast = await t.see(() => { const e = document.getElementById('parseh-toast'), b = e.getBoundingClientRect(); return {says: e.textContent, on: e.classList.contains('show') && b.width > 10 && b.left >= 0 && b.right <= innerWidth && b.bottom <= innerHeight, over: +getComputedStyle(e).zIndex > +getComputedStyle(document.getElementById('anki')).zIndex}; });
    t.eq(toast, {says: `added ✓ — a vocabulary card for “${P.says}”, with its recording (two linked cards, one each way), to “Closed early”`, on: true, over: true}, 'the answer is said over the page');
    const d = await deckOf(t, P.lang + '/closed-early');
    t.eq([d.items.map(i => /\ntarget: \[(\S+)\]/.exec(i.markdown)[1]), d.items.map(i => /\ndirection: (\S+)/.exec(i.markdown)[1]), d.items[0].markdown.includes('\nfront-audio: audio/' + c), d.audio], [[P.says, P.says], ['forward', 'reverse'], true, [c]], 'the card went in as it was pressed');
    if (P === FILM) t.eq([d.items[0].origin.label, d.items[0].origin.time], ['0:15', 15], 'from its own moment, not the second word\'s');
    await t.move(1300);
    t.eq([await v(t, '#afa'), await stat(t), await drawn(t, '#anki'), mp3(await t.later('the tray'))], [P.other[1], '', [true], [c]], 'the sheet of the next word is neither told nor closed, and the clip is kept');
    // a list of the decks that comes late does not undo what was picked since
    await fresh(t, 'Second');
    await forward(t);
    const g = t.holdAnswer(/GET \/exercises\/api\/decks\?/);
    await save(t);
    t.ok(g.seen && (await stat(t)).startsWith('added ✓'), 'its own card added, the decks are asked for again', [g.seen, await stat(t)]);
    await t.choose('#adeck', '');
    await t.fill('#adecknew', 'Another');
    await g.go();
    t.eq([await v(t, '#adeck'), await v(t, '#adecknew')], ['', 'Another'], 'a new deck chosen meanwhile stays chosen, with its name');
  });

  card('a card to Anki', P, async (t, P) => {
    await open(t, P, {going: true});
    await fresh(t, 'Words::One');
    const c = await clip(t, {press: 'e+5'});
    await t.see(() => { const r = document.querySelector('input[name=asndside][value=back]'); r.click(); });
    await t.press('#apreview');
    t.eq(await t.see(() => { const f = document.getElementById('apvframe'); return [f.getAttribute('sandbox'), [...f.contentDocument.querySelectorAll('audio')].map(a => a.getAttribute('src')).filter((x, i, all) => all.indexOf(x) === i)]; }), ['allow-same-origin', ['/clips/media/' + c]], 'shown first: with its recording, in a frame that runs nothing');
    await forward(t);
    await save(t);
    t.has(await stat(t), /^saved ✓/, 'saved: said');
    const a = Object.values(await t.later('anki')).flatMap(d => d.cards.map(x => [x, d.media]));
    t.eq([a.length, a[0][0].fa, a[0][0].snd_front, a[0][0].snd_back, a[0][1][a[0][0].snd_back]], [1, P.says, null, a[0][0].id + '-back-audio.mp3', 414], 'one note, its recording on the side that was asked, and the recording beside it');
    await t.move(1000);
    t.eq([await drawn(t, '#anki'), await media(t, P)], [[false], true], 'the sheet goes by itself, and what played plays on');
    await alt(t, P.other[0]);
    const h = t.holdAnswer(/POST \/anki\/cards$/);
    await t.press('#asave', {settle: false});
    await t.press('#asnd');
    await h.go();
    t.has(await stat(t), /^saved ✓/, 'another saved, a recording being cut meanwhile');
    await t.move(1500);
    t.eq([await drawn(t, '#anki'), await t.count('.pc-root')], [[true], 1], 'the sheet does not go from under the hand');
    await t.press('.pc-cut .pc-use');
    t.eq(await drawn(t, '#anki', '#asndprev'), [true, true], 'and the clip is put on it');
  });

  card('a card as markdown', P, async (t, P) => {
    await open(t, P);
    await copies(t);
    await to(t, 'md');
    const c = await clip(t);
    await t.see(() => document.querySelector('input[name=asndside][value=back]').click());
    await save(t);
    const [md, raw] = await copied(t);
    t.eq([raw, await stat(t)], [true, `copied ✓ — a vocabulary card for “${P.says}”. Paste it into a studio document or a deck’s “Add exercise”: the recording comes along from the clip tray when it is pasted there`], 'copied: where to paste it, and that its recording comes along');
    t.eq([md.includes(`\nback-audio: audio/${c}\n`), md.includes('front-audio'), md.includes(`\ntarget: [${P.says}]{tl}\n`), md.includes('\ndirection: both-repeat\n')], [true, false, true, true], 'what was chosen is what is written');
    const src = /\nsource: \[([^\]]*)\]\(([^)]*)\)\n/.exec(md);
    t.has(src && src[2], P === BOOK ? /^http:\/\/127\.0\.0\.1[:\d]*\/books\/english\/mini-en\/reader\/#/ : /^http:\/\/127\.0\.0\.1[:\d]*\/youtube\/v\/al-mercato-a1b2c3\/#t=15$/, 'with a way back to its place');
    t.has(await reads(t, P, md), `src="/clips/media/audio/${c}"`, 'and the studio reads it as a card');
    const dirs = () => t.see(() => ['#adirboth', '#adirrnd'].map(s => document.querySelector(s)).map(e => e.hidden ? '' : e.textContent).concat([...document.querySelectorAll('#adir .dbtn.on')].map(b => b.dataset.dir).join()));
    t.eq(await dirs(), [`${P.both} both (repeat)`, `${P.both} both (random)`, 'both'], 'both ways: the one after the other, or one of them at random');
    await t.press('#adirrnd');
    await save(t);
    const rnd = (await copied(t))[0];
    t.eq([rnd.includes('\ndirection: both-random\n'), (await reads(t, P, rnd)).slice(0, 7) !== 'NO CARD'], [true, true], 'at random: written so');
    await forward(t);
    await save(t);
    t.lacks((await copied(t))[0], 'direction', 'one way: nothing is written');
    await t.press('#adirrnd');
    await to(t, 'anki');
    t.eq(await dirs(), [`${P.both} both`, '', 'both'], 'Anki has no random: it is both');
    await to(t, 'deck');
    t.eq((await dirs()).slice(0, 2), [`${P.both} both (repeat)`, `${P.both} both (random)`], 'a deck has the two');
    await to(t, 'md');
    await t.press('#apreview');
    t.has(await t.see(() => document.getElementById('apvframe').contentDocument.querySelector('.ex-flashcard .ex-card-audio audio').getAttribute('src')), c, 'shown before it is copied, it has its recording');
  });

  card('a free card', P, async (t, P) => {
    await open(t, P);
    await copies(t);
    await to(t, 'md');
    const first = await clip(t), [en, ctx, tr] = [await v(t, '#aen'), await v(t, '#actx'), await v(t, '#atr')], word = `[${P.says}]{tl}`, line = n => `![](audio/${n})`;
    await save(t);
    await t.press('#akjolly');
    t.eq(await drawn(t, '#ajollyrow', '#afarow', '#asndsides', '#asndprev .ajollyinto'), [true, false, false, true], 'its four boxes, and no side to choose for the recording');
    t.eq(await t.text('#asndprev .ajollyinto'), 'in the jolly box the cursor was last in (the back\'s main text until one has been)', 'which goes where it says');
    t.eq(await jolly(t), [word, tr, `${en}\n${line(first)}`, ctx], 'they hold what the card had');
    await t.press('#asnddel');
    t.eq([(await jolly(t))[2], await drawn(t, '#asndprev'), mp3(await t.later('the tray'))], [en, [false], [first]], 'the recording taken off: its line goes, and what was copied keeps its clip');
    await t.press('#ajfs');
    await t.see(() => { const e = document.getElementById('ajfs'); e.value = 'one\ntwo'; e.dispatchEvent(new Event('input', {bubbles: true})); e.setSelectionRange(3, 3); });
    const second = await clip(t);
    t.eq((await jolly(t))[1], `one\n${line(second)}\ntwo`, 'a new one goes under the line the cursor was on');
    await save(t);
    const md = (await copied(t))[0];
    t.eq([/\ncard-type: jolly\n/.test(md), md.includes(`front-secondary: |\n  one\n  ${line(second)}\n  two\n`), (await reads(t, P, md)).includes(`src="/clips/media/audio/${second}"`)], [true, true, true], 'copied with it, and the studio reads it');
    await t.press('#ajbs');
    const third = await clip(t, {press: 'e+'});
    t.eq([(await jolly(t))[1], (await jolly(t))[3].includes(line(third)), mp3(await t.later('the tray')).includes(second)], ['one\ntwo', true, true], 'cut again, it goes to the box pressed last, and the line of the old one goes');
    await t.fill('#ajbs', ctx);
    await save(t);
    t.eq([(await copied(t))[0].includes('audio/'), await stat(t)], [false, 'copied ✓ — a jolly card. Paste it into a studio document or a deck’s “Add exercise” — the recording is not on the card: its line was taken out of the fields'], 'its line taken out by hand: copied without it, and said');
    await t.press('#apreview');
    t.eq([await t.see(() => document.getElementById('apvframe').contentDocument.querySelectorAll('.ex-flashcard audio').length), await jolly(t)], [0, [word, 'one\ntwo', en, ctx]], 'shown without it too, and nothing puts it back');
    await t.press('#akvocab'); await t.press('#akjolly');
    t.lacks((await jolly(t)).join('\n'), 'audio/', 'nor choosing the kind of card again');
    const fourth = await clip(t, {press: 'e+5'}), left = mp3(await t.later('the tray'));
    t.eq([left.includes(third), left.includes(fourth)], [false, true], 'a clip that no card has goes from the tray when another takes its place');
    await t.press('#asnddel');
    t.eq([mp3(await t.later('the tray')).includes(fourth), (await jolly(t)).join().includes('audio/')], [false, false], 'and when it is taken off');
  });

  card('a clip and no card', P, async (t, P) => {
    await open(t, P);
    await to(t, 'md');
    await t.press('#akjolly');
    await t.press('#ajbs');
    await t.key('End');
    await t.type(null, ' (last)');
    await t.press('#ajfs');
    await t.press('#akvocab');
    const c = await clip(t);
    await t.press('#akjolly');
    const j = await jolly(t);
    t.eq([j[1].endsWith(`![](audio/${c})`), j.filter(x => x.includes('audio/')).length, j[3].endsWith(' (last)')], [true, 1, true], 'cut before the free card is chosen: it goes to the box the cursor was last in');
    await shut(t);
    t.eq(mp3(await t.later('the tray')), [], 'the sheet put away and no card made: the clip is not kept');
    await alt(t, P.other[0]);
    const d = await clip(t);
    await t.press('#akjolly');
    t.ok((await jolly(t))[2].endsWith(`![](audio/${d})`), 'no box pressed yet: the back\'s first', await jolly(t));
  });

  card('a browser that copies nothing', P, async (t, P) => {
    await open(t, P);
    await to(t, 'md');
    const c = await clip(t);
    await t.see(() => { Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: () => Promise.reject(new DOMException('not allowed', 'NotAllowedError'))}}); document.execCommand = () => false; });
    await save(t);
    const o = await t.see(() => { const e = document.getElementById('amdout'); return {md: e.value, has: document.activeElement === e, all: e.selectionStart === 0 && e.selectionEnd === e.value.length}; });
    t.eq([await drawn(t, '#amdrow'), o.has, o.all, await stat(t)], [[true], true, true, 'not copied — the browser would not put it on the clipboard: the markdown is below, to copy by hand'], 'the card is written on the sheet, chosen, to be copied by hand');
    t.has(await reads(t, P, o.md), c, 'whole, with its recording');
    await shut(t);
    await t.move(1000);
    t.eq(mp3(await t.later('the tray')), [c], 'whose clip is kept');
    await alt(t, P.word);
    t.eq(await drawn(t, '#amdrow'), [false], 'the next sheet has nothing of it');
  });

  card('a card of a whole chunk', P, async (t, P) => {
    await t.open(P.path);
    await quiet(t);
    if (P === BOOK) await t.press('#hovermode');
    await over(t, P.chunk[0]);
    t.eq(await t.text('#cloud .mkcard'), '+ card', 'the cloud of a chunk offers a card');
    await t.press('#cloud .mkcard');
    t.eq([await drawn(t, '#anki'), await v(t, '#afa')], [[true], P.chunk[1]], 'and its sheet has the whole of it');
  });

  card('the sheet on a small screen', P, async (t, P) => {
    await t.resize(400, 820);
    await open(t, P);
    for (const w of ['deck', 'md', 'anki']) {
      await to(t, w);
      if (w === 'md') await t.press('#akjolly');
      t.eq(await t.see(() => [[...document.querySelectorAll('#anki button, #anki input, #anki select, #anki textarea, #anki audio, #anki .atarget')].filter(e => { const b = e.getBoundingClientRect(); return b.width && (b.left < 0 || b.right > innerWidth); }).map(e => e.id || e.className), document.documentElement.scrollWidth <= innerWidth + 1]), [[], true], `${w}: nothing is past the edge`);
      await t.bring('#asave');
      const b = await t.box('#asave');
      t.ok(b.top >= 0 && b.bottom <= b.H, `${w}: its button can be reached`, b);
    }
    await to(t, 'deck');
    await t.press('#asnd');
    const b = await t.box('.pc-cut');
    t.ok(b.left >= 0 && b.right <= b.W, 'and so can the recording be cut', b);
  });

  card('the card kit did not load', P, async (t, P) => {
    const GONE = 'the card kit (lib/cardkit.js) did not load: reload the page', said = [];
    await t.page.addInitScript(() => Object.defineProperty(window, 'ParsehCards', {get: () => undefined, set() {}}));
    await open(t, P);
    t.eq([await t.see(() => [typeof window.ParsehCards, document.getElementById('asnd').disabled, document.getElementById('asnd').title]), await drawn(t, '#asndwhy'), await t.text('#asndwhy')], [['undefined', true, GONE], [true], GONE], 'nothing can be cut, and why');
    for (const w of ['deck', 'md']) { await to(t, w); said.push(await stat(t)); await save(t); said.push(await stat(t)); }
    await to(t, 'anki');
    t.eq([...said, await stat(t)], [GONE, GONE, GONE, GONE, ''], 'nor a card made for a deck or copied: said when it is chosen and when it is pressed; Anki does without it');
  });
}

/* the sheet of the word `at`, asked for what it says of its recording */
const why = t => t.see(() => { const b = document.getElementById('asnd'), w = document.getElementById('asndwhy'); return b.disabled ? [b.title, w.hidden ? '' : w.textContent] : 'can be cut'; });
const cutAt = async (t, at) => { await alt(t, at); await t.press('#asnd'); const e = await edges(t), src = await t.see(() => new URL(document.querySelector('.pc-root .pc-play').src).pathname), w = await v(t, '#afa'); return [w, e, src]; };
const both = async t => { await shut(t); await shut(t); };

page('words where nothing is between them', {scene: 'cards', refusals: NONE, expect: EXPECT}, async t => {
  await t.open('/books/japanese/mini-ja/reader/');
  await quiet(t);
  t.eq(await cutAt(t, ['.p1 [data-c="6"] .wd[data-k="2"]', 0]), ['柴刈り', ['1.70', '2.06'], '/books/japanese/mini-ja/audio/part1.mp3'], 'a word of a line that says its words: its share is counted in them');
  await shut(t);
  t.eq([await drawn(t, '#anki', '#asndprev'), await t.later('the tray')], [[true, false], {}], 'the editor put away: the sheet stays, with no clip');
  await shut(t);
  t.eq((await cutAt(t, ['.p1 [data-c="4"] .wd', 0])).slice(1), [['1.10', '1.62'], '/books/japanese/mini-ja/audio/part1.mp3'], 'a chunk with none is taken whole');
  await both(t);
  const late = await t.see(() => +document.querySelector('.sub[data-s="5"]').dataset.from), [, e, src] = await cutAt(t, [`.p1 [data-c="${late}"] .wd`, 0]);
  t.eq([e, src], [['2.58', '2.96'], '/books/japanese/mini-ja/audio/part2.mp3'], 'a book read in two recordings: the second is cut, at its own seconds');
  await t.press('.pc-cut .pc-use');
  const [r] = Object.values(await t.later('the tray'));
  t.eq([r.source.narration, r.source.book, r.source.start], ['n2', '/books/japanese/mini-ja', +e[0]], 'and the clip says so');
  await t.open('/youtube/v/kyou-no-tenki-d4e5f6/');
  await quiet(t);
  t.eq((await cutAt(t, ['.seg[data-i="2"] .w[data-j="1"] .wd[data-k="0"]', 0])).slice(0, 2), ['天気', ['10.24', '11.39']], 'in a video, the same');
  await both(t);
  await over(t, '.seg[data-i="3"] .w[data-j="2"]');
  await t.press('#cloud .mkcard');
  await t.press('#asnd');
  t.eq(await edges(t), ['15.73', '18.27'], 'and a chunk of it');
});

page('a recording that cannot be cut', {scene: 'cards', refusals: NONE, expect: EXPECT}, async t => {
  const says = w => [w, w], sub = async label => { await alt(t, [`.p1 [data-c="${await t.see(l => +[...document.querySelectorAll('.sub')].find(s => s.querySelector('.lab').textContent.trim() === l).dataset.from, label)}"] .wd`, 0]); const w = await why(t); await shut(t); return w; };
  await t.open('/books/french/mini-fr/reader/');
  await alt(t, ['.p1 [data-c="1"] .wd', 0]);
  const none = await why(t);
  t.ok(/no narration file/.test(none[0]) && none[0] === none[1], 'a book nobody reads out: said', none);
  await t.see(() => document.getElementById('asnd').click());
  t.eq(await t.count('.pc-root'), 0, 'and nothing opens');
  await t.open('/books/japanese/mini-jb/reader/');
  t.eq(await sub('2.3'), says('none of this book’s recordings covers 2.3 yet: add one for it, or widen what one covers, under narration'), 'a place that no recording has');
  t.eq(await sub('1.3'), says('1.3 was timed in the recording n2, whose file is not on this machine'), 'one whose recording has gone');
  t.eq(await sub('2.2'), 'can be cut', 'and one that has it');
  await t.open('/books/english/mini-en/reader/');
  await alt(t, [`.p1 [data-c="${await t.see(() => +[...document.querySelectorAll('.sub')].pop().dataset.from)}"] .wd`, 0]);
  t.ok(/no times yet/.test((await why(t))[0]), 'one nobody has timed', await why(t));
  await t.page.addInitScript(() => { window.YT = {Player: function () {}}; });     // YouTube's own script is there, and its player never is
  await t.open('/youtube/v/kL9mN1oP3qR/');
  await alt(t, FILM.word);
  t.eq([await why(t), await t.text('#atime'), await v(t, '#afa')], [says('the YouTube player has not loaded, so there is no sound to record'), '0:15', 'chilo'], 'a YouTube video whose player is not there');
  await to(t, 'deck');
  t.eq(await options(t), ['*+ new deck…'], 'its card can be made all the same');
});

page('a card with a frame of the video', {scene: 'cards', refusals: NONE, expect: EXPECT}, async t => {
  await open(t, FILM, {going: true});
  await to(t, 'deck');
  await fresh(t, 'Frames');
  const c = await clip(t);
  await t.press('#ashot');
  t.eq([await drawn(t, '#ashotprev'), await t.see(() => { const i = document.getElementById('ashotimg'); return [i.naturalWidth, i.naturalHeight]; }), await t.see(() => +document.querySelector('#film').currentTime.toFixed(1))], [[true], [320, 180], 16.2], 'the frame is the video\'s alone, and the video stands where it stood');
  await t.press('#apreview');
  const shown = await t.see(() => { const d = document.getElementById('apvframe').contentDocument; return [[...d.querySelectorAll('.ex-card-audio audio')].map(a => a.getAttribute('src')), [...d.querySelectorAll('img.ex-card-image')].map(a => a.getAttribute('src').replace(/[^/]*$/, ''))]; });
  t.eq(shown, [['/clips/media/audio/' + c], ['/clips/media/images/']], 'the card is shown with both');
  await forward(t);
  await save(t);
  const d = await deckOf(t, 'italian/frames');
  t.eq([await stat(t), d.images.length, d.items[0].markdown.includes('\nback-image: images/' + d.images[0])], ['added ✓ — a vocabulary card for “chilo”, with its recording and its frame, to “Frames” — open the deck', 1, true], 'and goes into the deck with both, the frame on the back');
  await to(t, 'anki');
  await fresh(t, 'Italiano');
  await forward(t);
  await save(t);
  const [a] = Object.values(await t.later('anki'));
  t.has(a.cards[0].img_back, /-back\.jpg$/, 'to Anki the same');
  await t.move(1000);
  // the card is of the caption its word is in, wherever the video stands
  await t.see(() => { document.querySelector('#film').pause(); document.querySelector('#film').currentTime = 33; });
  await t.settle();
  await alt(t, FILM.other[0]);
  t.eq([await t.text('#atime'), await v(t, '#asrc'), await t.see(() => Math.round(document.querySelector('#film').currentTime))], ['0:11', 'Italian at the market: a short dialogue for beginners — 0:11', 33], 'the video at 0:33, a word of 0:11: the card is of 0:11');
  await to(t, 'deck');
  await forward(t);
  await save(t);
  const o = (await deckOf(t, 'italian/frames')).items.map(i => i.origin).find(o => o.label === '0:11');
  t.eq(o && [o.time, o.url], [11, '/youtube/v/al-mercato-a1b2c3/#t=11'], 'and its way back too');
});
page('an export of Anki given to the page that takes it back', {scene: 'cards', refusals: [/sync\/upload/]}, async t => {
  const drop = async (name, bytes) => { const asked = []; t.page.once('filechooser', c => asked.push(c)); await t.press('#drop'); await asked[0].setFiles({name, mimeType: 'application/octet-stream', buffer: Buffer.from(bytes)}); await t.settle(); return t.see(() => { const i = document.querySelector('#upinfo'); return [i.className, i.textContent]; }); };
  await t.open('/anki/sync/'); await t.press('[data-done="1"]');
  const bad = await drop('notes.apkg', 'not a zip'); t.eq([bad[0], /not an \.apkg/.test(bad[1]), await t.later('the inbox')], ['note bad', true, {}], 'a file that is none is refused in words, and not kept');
  const ZIP = 'PK\x03\x04 the cards \x00\xff', name = '20260115-090001-my deck_.apkg', said = await drop('../my deck!.apkg', Buffer.from(ZIP, 'latin1')), kept = await t.later('the inbox');
  t.eq([said[0], said[1].replace(/\d{8}-\d{6}/, 'WHEN')], ['note good', `Saved as youtube/anki/inbox/WHEN-my deck_.apkg (${ZIP.length} bytes).`], 'the page says where it is kept');
  t.eq([Object.keys(kept).map(n => n.replace(/^\d{8}-\d{6}/, name.slice(0, 15))), Object.values(kept)], [[name], [Buffer.from(ZIP, 'latin1').toString('hex')]], 'in Anki\'s inbox, byte for byte, under a name the server gave');
  await t.reload(); t.eq((await t.texts('.pick')).length, 1, 'and the page opened again offers it');
});

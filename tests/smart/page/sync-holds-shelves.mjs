// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT IS HERE AND WHAT IS ON THE COMPUTER, on a device's shelves (lib/appholds.js, lib/takebar.js, lib/appshelf.js; docs/app-ui.md, "What a device
   holds"): a thing left on the computer and taken again, the select mode, the bin, a channel's page, and Settings -> What this device holds.
   The computer is Parseh too (scenes/sync-holds.py), so that what a press here does there is asked of it. */
import { page } from '../stage.mjs';

const at = open => ({scene: 'holds/a device and its computer', form: 'phone', open, refusals: [/\/audio\//, /waveform\.json/, /favicon/]});
const BOOK = 'book:english/mini-far', FILM = 'video:english/far-market-c0ffee', OTHER = 'video:english/far-other-c0ffee', DECK = 'english/everyday-english';
const where = t => t.later('what is where'), became = t => t.later('what became of the rest');
const BAR = '.dk-actionbar:not([hidden])', SHEET = '.dk-sheet.dk-in';
const called = async (t, scope, words) => '#' + await t.see(([scope, words]) => { const b = [...document.querySelectorAll(scope + ' button')].find(b => b.textContent.includes(words) && b.getClientRects().length); if (!b) throw Error('no button says ' + words); return b.id || (b.id = 'the-' + words.replace(/\W/g, '')); }, [scope, words]);
const fits = async (t, what, scope = '.dk-sheet, .app-else, .ah-settings, .dk-actionbar') => t.eq([Math.max(0, await t.sideways() - 1), await t.small(scope)], [0, []], what + ': nothing past the sides, every button a finger’s size');
const elsewhere = t => t.see(() => [...document.querySelectorAll('.app-else')].map(c => c.getAttribute('data-owner')).sort());
const says = async (t, sel) => ((await t.text(sel)) || '').replace(/\s+/g, ' ');
const fab = t => t.see(() => [...document.querySelectorAll('.app-add-fab')].filter(e => e.getBoundingClientRect().height).length);
/* a card held until it is ticked and the select bar is up */
const pick = async (t, sel) => { await t.move(3000); await t.hold(sel); };             // (the list goes back to where it was left for its first 2.5 s)
const leave = async t => { await t.press(await called(t, SHEET, 'Leave on')); await t.move(3000); };

page('holds: a book left on the computer, and taken again', at('/books/english/mini-far/reader/'), async t => {
  const was = (await where(t)).desk;
  await t.press('[data-parseh-gear]');
  if (await t.shown('[data-pg-index=ondevice]')) await t.press('[data-pg-index=ondevice]');
  await t.press(await called(t, '#ah-gear', 'Where it is'));
  const d = await says(t, SHEET);
  t.ok(/“A Book Far Away” · where it is/.test(d) && /and on Study desk \(as of its sync/.test(d) && /nothing deleted anywhere/.test(d), 'the sheet says that it is in both places, since when, and that leaving it there deletes nothing', d);
  await fits(t, 'the sheet');
  await leave(t);
  t.eq([await t.see(() => location.pathname), (await where(t)).book], ['/m/books/', false], 'left there: it is off this device, and the page is the books’ shelf');
  const card = `.app-else[data-owner="${BOOK}"]`, c = await says(t, card);
  t.ok(/On Study desk · \d+ (KB|MB), 6 recordings \d+ (KB|MB)/.test(c), 'where a card says it is on the computer, with what it weighs', c);
  await fits(t, 'the shelf');
  await t.later('a sync, twice');
  const now = await where(t);
  t.eq([now.desk, now.there.length], [was, 7], 'the computer has it as it had, recordings and all, and never hears of a deletion or a change');
  await t.press(card + ' .ah-fetch');
  const f = await says(t, SHEET);
  t.ok(/6 recordings: each fetched later/.test(f) && /Take with everything · /.test(f) && /Take · /.test(f) && /free on this device/.test(f), 'Take says what comes, what stays there and the room there is', f);
  await fits(t, 'what comes');
  await t.press(SHEET + ' .dk-sheet-foot .dk-primary');
  await t.move(20000);
  const back = await where(t);
  t.eq([back.book, back.here], [true, []], 'taken: it is here again, without its recordings as the first time');
  t.eq([await t.count(card), await t.count('.m-book[data-book="english/mini-far"]')], [0, 1], 'and its card is one of the shelf’s own');
});

page('holds: Settings, What this device holds', at('/m/settings/holds/'), async t => {
  const st = await t.see(() => ({kinds: [...document.querySelectorAll('select[data-tb-f=kind] option')].map(o => o.textContent), sw: [...document.querySelectorAll('[data-light]')].map(i => [i.dataset.light, i.checked]),
    bins: [...document.querySelectorAll('.ah-binhead ~ .as-card h3')].map(h => h.textContent), head: document.querySelector('.ah-binhead').textContent}));
  t.ok(/^Every kind · \d+$/.test(st.kinds[0]) && ['Books', 'Exercise decks'].every(k => st.kinds.some(x => new RegExp('^' + k + ' · [1-9]').test(x))), 'the list can be of one kind, each with how many', st.kinds);
  t.eq(st.sw, [['book', true], ['video', true], ['doc', true]], 'a device takes books, videos and documents without what is heavy');
  t.has(st.head, 'Recently deleted, for 30 days', 'the bins stand under one heading');
  t.eq([st.bins.slice(0, 2), await t.text('[data-bin] h3')], [['Recently deleted books', 'Recently deleted documents'], 'Recently deleted exercise decks'], 'the books’, the documents’, and the decks’ by the name they have everywhere');
  const rows = () => t.see(() => [...document.querySelectorAll('.ah-holdlist .ah-thing:not(.tb-out):not(.tb-folded) .as-dim')].map(x => x.textContent));
  await fits(t, 'the list');
  for (const [kind, name] of [['book', 'Book'], ['deck', 'Exercise deck']]) {
    await t.choose('select[data-tb-f=kind]', kind);
    const r = await rows();
    t.ok(r.length > 1 && !r.some(x => !x.startsWith(name + ' · ')), `only the ${kind}s, each with its size and where it is`, r);
  }
});

page('holds: a channel’s page has its own videos of the computer alone', at('/m/videos/'), async t => {
  await t.post('/m/holds/api/remove', {owners: [FILM, OTHER], sync: true});
  await t.reload();
  t.eq(await elsewhere(t), [FILM, OTHER], 'the videos’ shelf has both that are on the computer only');
  const v = await t.see(() => ({cards: document.querySelectorAll('.tb-shelf .m-book[data-video], .m-shelf .m-book[data-video]').length, channels: document.querySelectorAll('.m-chancard').length,
    links: [...document.querySelectorAll('.m-chead a, a.tb-sub')].map(a => a.getAttribute('href')), unknown: /Unknown channel/.test(document.body.innerText)}));
  t.ok(v.cards > 0 && !v.channels && !v.unknown && v.links.includes('/m/videos/another-channel-far-away/') && !v.links.some(h => !/^\/m\/videos\/[^/]+\/$/.test(h)), 'videos under their channel’s name, a link to its page', v);
  await fits(t, 'the shelf');
  await t.open('/m/videos/' + t.notes.channel + '/');
  t.eq(await elsewhere(t), [FILM], 'a channel’s page has its own, and no other channel’s');
  const a = await t.see(() => { const a = document.querySelector('.m-tagline a'); return [getComputedStyle(a).color !== 'rgb(0, 0, 238)', a.getBoundingClientRect().height >= 47.5]; });
  t.eq(a, [true, true], 'the way back to all channels is in the page’s colours, a finger’s size');
});

page('holds: a channel’s name leads to its videos, though they are all on the computer', at('/m/videos/'), async t => {
  await t.post('/m/holds/api/remove', {owners: [FILM, OTHER], sync: true});
  await t.reload();
  const [far, own] = ['/m/videos/another-channel-far-away/', '/m/videos/' + t.notes.channel + '/'];
  await t.press(`a.tb-sub[href="${far}"]`);
  t.eq([await t.see(() => location.pathname), await t.text('h1'), await elsewhere(t)], [far, 'Another channel far away', [OTHER]], 'its page has its name, and its video as on the shelf');
  const card = `.app-else[data-owner="${OTHER}"]`;
  t.has(await says(t, card), 'On Study desk', 'marked with where it is');
  await fits(t, 'the channel’s page');
  await t.later('the computer goes silent');
  await t.reload();
  await t.move(6000);
  t.eq([await t.text('h1'), await elsewhere(t), await t.see(s => document.querySelector(s).classList.contains('ah-away'), card)], ['Another channel far away', [OTHER], true], 'with the computer away the page is the same, and says that it cannot be reached');
  await t.later('the computer is back');
  await t.open(own);
  t.eq([await elsewhere(t), await t.count('.m-book:not(.app-else)') > 0], [[FILM], true], 'a channel with videos here too has both');
  await t.press('.m-tagline a');
  t.eq(await t.see(() => location.pathname), '/m/videos/', 'and the way back is the videos’ shelf');
});
page('holds: a channel that no computer has', {...at('/m/videos/no-such-channel/'), refusals: [/no-such-channel/, /favicon/]}, async t => {
  t.has(await says(t, 'body'), 'no such channel', 'is still said not to be there');
});

page('holds: a deck left on the computer from the decks’ shelf', at('/exercises/'), async t => {
  await pick(t, `article[data-path="${DECK}"] .badges`);
  const b = await says(t, BAR);
  t.ok(/1 selected/.test(b) && /Where it is/.test(b), 'a card held is ticked, and the bar has Where it is', b);
  await t.press(await called(t, BAR, 'Where it is'));
  const d = await says(t, SHEET);
  t.ok(/“Everyday English” · where it is/.test(d) && /and on Study desk/.test(d), 'the same sheet, with the deck’s name', d);
  await fits(t, 'the sheet');
  await leave(t);
  const r = await became(t);
  t.eq([r.here.deck, r.there.deck], [false, true], 'it is off the device, and stays on the computer');
  t.has(await says(t, `.app-else[data-owner="deck:${DECK}"]`), 'On Study desk', 'and the shelf says where it is');
});

page('holds: where a deck is, from its own ⋯', at('/exercises/deck/persian/persian-words/'), async t => {
  await t.press('#ad-deckmore');
  await t.press('#ad-rmdeck');
  t.has(await says(t, SHEET), '“Persian words” · where it is', 'the same sheet');
  await t.press(await called(t, SHEET, 'Keep it'));
  t.eq([await t.count(SHEET), (await became(t)).here.words], [0, true], 'Keep it here keeps it');
});

page('holds: a document left on the computer from the studio', at('/studio/'), async t => {
  await pick(t, `#cards a.card[data-id="${t.notes.doc}"]`);
  t.ok(/1 selected.*Where it is/.test(await says(t, BAR)) && await t.see(() => location.pathname) === '/studio/', 'a card held is ticked, and does not open', await says(t, BAR));
  await fits(t, 'the bar');
  await t.press(await called(t, BAR, 'Where it is'));
  await leave(t);
  const r = await became(t);
  t.eq([r.here.doc, r.there.doc], [false, true], 'it is off the device, and stays on the computer');
});

page('holds: a document no computer has yet', at('/studio/'), async t => {
  const m = await t.post('/studio/api/docs', {markdown: '---\nlang: en\ntitle: Only here\n---\n# Only here\n\nA line.\n'}), id = m.meta.id, card = `#cards a.card[data-id="${id}"]`;
  await t.reload();
  await pick(t, card);
  t.eq(await t.see(() => ({where: document.querySelector('#ah-sel-where').disabled, del: document.querySelector('#ah-sel-delete').disabled, first: [...document.querySelectorAll('.dk-actionbar')].find(b => !b.hidden).firstElementChild.dataset.dk})),
    {where: true, del: false, first: 'seldone'}, 'it cannot be left anywhere: Where it is is greyed, Delete is not, Done comes first');
  const a = Object.values((await t.post('/m/holds/api/can-remove', {owners: [await t.attr(card, 'data-ah-item')]})).answers);
  t.ok(a.length === 1 && a[0].ok === false && /only-copy|unsent/.test(a[0].reason), 'and the device itself refuses to let its only copy go', a);
  await t.press('#ah-sel-delete');
  t.ok(/Delete “Only here”\?.*bin on this device.*30 days/.test(await says(t, SHEET)), 'Delete asks first, and names the bin and the thirty days', await says(t, SHEET));
  await t.press(SHEET + ' .dk-primary');
  await t.move(2000);
  let r = await became(t);
  t.eq([r['only here'], r['docs in the bin']], [0, 1], 'it is in the bin, not gone');
  await t.open('/m/settings/holds/');
  await t.press('[data-putback-doc]');
  r = await became(t);
  t.eq([r['only here'], r['docs in the bin']], [1, 0], 'and Put back puts it back');
});

page('holds: a book with no reader yet, deleted and put back', at('/m/books/'), async t => {
  const card = `.m-book[data-unbuilt][data-book="${t.notes.unbuilt}"]`;
  await t.move(3000);
  await t.press(card);
  const c = await says(t, SHEET);
  t.ok(/built yet/.test(c) && /This device does not build a reader/.test(c) && /Where it is/.test(c), 'its card opens a sheet: what this device cannot do, and where the book is', c);
  t.has(c, 'cannot build it either', 'and that its computer, which accepts no jobs, cannot build it either');
  await fits(t, 'the sheet');
  await t.back();
  t.eq(await t.count(SHEET), 0, 'back closes it');
  await t.hold(card);
  const b = await t.see(() => { const b = [...document.querySelectorAll('.dk-actionbar')].find(x => !x.hidden), on = [...b.children].filter(c => c.getClientRects().length), at = on.map(c => c.getBoundingClientRect());
    return {first: on[0].dataset.dk, filled: b.querySelectorAll('.dk-primary').length, row: b.getBoundingClientRect().height < 90, apart: at.every((r, i) => !i || r.left >= at[i - 1].right - 0.5), whole: b.scrollWidth <= b.clientWidth + 1 && on.every(c => c.scrollWidth <= c.clientWidth + 1)}; });
  t.eq(b, {first: 'seldone', filled: 0, row: true, apart: true, whole: true}, 'the select bar: Done first, none filled, all in one row and none cut');
  t.ok(/Where it is….*Delete…/.test(await says(t, BAR)), 'with Where it is and Delete', await says(t, BAR));
  t.eq(await fab(t), 0, 'and no + Add behind it');
  await t.press(card);
  t.eq([/0 selected/.test(await says(t, BAR)), await t.see(() => [...document.querySelectorAll('.dk-actionbar:not([hidden]) [data-dk=selact]')].map(b => b.disabled))], [true, [true, true]], 'nothing ticked: both are greyed');
  await t.press(card);
  await t.press('#ah-sel-delete');
  t.has(await says(t, SHEET), 'bin on this device', 'Delete asks');
  await t.press(SHEET + ' .dk-primary');
  await t.move(2000);
  let r = await became(t);
  t.eq([r.here.unbuilt, r['books in the bin'], await t.count(card)], [false, 1, 0], 'it is off the shelf, and in the bin');
  await t.open('/m/settings/holds/');
  await t.press('[data-putback-book]');
  r = await became(t);
  await t.open('/m/books/');
  t.eq([r.here.unbuilt, await t.count(card)], [true, 1], 'Put back: it is on the shelf again');
});

page('holds: a book with no reader yet, and a computer that builds one', {...at('/m/books/'), scene: 'holds/its computer builds readers'}, async t => {
  await t.move(3000);
  await t.press(`.m-book[data-unbuilt][data-book="${t.notes.unbuilt}"]`);
  t.has(await says(t, SHEET), 'Have Study desk build it', 'the sheet offers to have it built there');
  await t.press('#app-build');
  t.has(await says(t, '.dk-send-sheet.dk-in'), 'builds its reader', 'and the next says what the computer does with it');
});

page('holds: no + Add on the page that adds', at('/m/videos/add/'), async t => {
  t.eq([await fab(t), await t.shown('#flow > [data-step].dk-current')], [0, true], 'the page is there, and nothing lies over its Next');
  await t.open('/');
  t.has(await says(t, '.m-door[href="/studio/"] .m-dwhat'), 'Documents you read and write', 'what the hub says the studio is');
});

/* A SHELF THAT FOLDS IS FOLDED BEFORE IT CAN BE PRESSED (a0.8.11): with the computer's books the list is a long one, its languages closed.  It was
   asked of this device's few first, stood open, and closed 60 ms later under the finger: a book held then was no longer there. */
page('holds: a long shelf never stands open first', {...at('/m/books/'), scene: 'holds/a computer with a long shelf'}, async t => {
  await t.page.addInitScript(() => { const seen = window.__seen = [], c = new MessageChannel(); let asked = false;      // (what stands between two tasks can be drawn, and pressed)
    c.port1.onmessage = () => { asked = false; if (!document.querySelector('.tb-bar')) return; const k = [...document.querySelectorAll('.tb-shelf .m-book')].filter(b => b.getClientRects().length).length; if (seen[seen.length - 1] !== k) seen.push(k); };
    new MutationObserver(() => { if (!asked) { asked = true; c.port2.postMessage(0); } }).observe(document, {childList: true, subtree: true, attributes: true}); });
  await t.open('/m/books/'); await t.move(3000);
  t.ok(await t.count('.tb-shelf .app-else') >= 30, 'the computer’s books are on it');
  t.eq(await t.see(() => window.__seen), [0], 'from the moment the list is grouped, no book of a closed language is in sight');
  const mine = '.tb-shelf .m-book[data-ah-item^="book:english/"]';
  await t.press('.tb-head[data-tb-group="en"]'); await pick(t, mine);
  t.eq([await t.shown(BAR), await t.count(mine + '.dk-chosen')], [true, 1], 'its language opened, a book held is ticked, and the select bar is up');
});
page('holds: a list its own page draws again is folded at once', {...at('/m/books/'), scene: 'holds/a computer with a long shelf'}, async t => {
  t.eq(await t.see(async () => { const l = document.createElement('div'); document.body.append(l); const put = n => { for (let i = 0; i < n; i++) l.append(Object.assign(document.createElement('p'), {textContent: 'x'})); };
    const turn = () => new Promise(go => { const c = new MessageChannel(); c.port1.onmessage = go; c.port2.postMessage(0); }), lit = () => [...l.querySelectorAll('p')].filter(b => b.getClientRects().length).length;
    put(20); ParsehTakeBar.mount({door: 'a test', list: () => l, describe: n => ({lang: [...l.children].indexOf(n) % 2 ? 'it' : 'en', where: 'here'}), languages: [{code: 'en', name: 'English'}, {code: 'it', name: 'Italian'}], noun: ['thing', 'things']});
    const few = lit(); put(20); await turn(); return [few, lit()]; }), [20, 0], 'twenty stand open; twenty more, and they are folded before anything is drawn');
});

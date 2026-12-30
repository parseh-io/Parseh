// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK OR A VIDEO ADDED WITH ITS GLOSSES STILL BLANK (/books/add/, /youtube/add/, and a device's own two pages): what the pages say of
   it, the part Parseh is asked to gloss, the library's count of what is glossed.  Scenes: scenes/books-glossing.py. */
import { page } from '../stage.mjs';
import { gear, NO_SOUND, row } from '../scenes/reader-hands.mjs';
import { NO_WAVE, below, hover, youtube } from '../scenes/books-hands.mjs';
import { faint, said } from '../scenes/speech-hands.mjs';

const adding = (name, scene, o, fn) => page('adding: ' + name, {scene: 'adding/' + scene, open: true, refusals: [...NO_SOUND, NO_WAVE], ...o}, async t => { await youtube(t); await fn(t); });
const path = t => t.see(() => location.pathname);
const FA = 'من کتاب را خواندم. او به خانه رفت.\n\nهوا سرد بود. ما چای نوشیدیم.', CAPS = '0:01\nسلام دنیا\n0:05\nخداحافظ دوست من\n0:09\nمن کتاب را خواندم\n';
const LATER = /A part can be glossed by Parseh later.*gloss a stretch/, started = t => t.wrote(/glossjob\/start/).length;

/* ---------------------------------------------------------------- a book, on the computer */
async function book(t, code, title, text, how = 'sentence') {
  if (await path(t) !== '/books/add/') await t.open('/books/add/');
  await t.press('#paths .path[data-path="new"]');
  await t.choose('#lang', code);
  await t.fill('#title', title);
  await t.fill('#title_latin', title);
  await t.fill('#chtext', text);
  await t.choose('#how', how);
}
for (const theme of ['light', 'dark', 'sepia']) adding('a book, and a part of it for Parseh, ' + theme, 'book', {dark: theme === 'dark', storage: {parseh_theme: theme}}, async t => {
  await drawn(t, theme === 'dark');
  await book(t, 'fa', 'Ketab-e pare', FA);
  t.has(await said(t, '#mkownsay'), 'Parseh has dictionaries (bilingual).', 'the page says what Parseh has for the two languages');
  t.eq([await said(t, '#mkpart'), await t.see(() => document.getElementById('mkpart').disabled)], ['Make it, and pick a part for Parseh', false], 'a part can be asked for');
  t.has(await said(t, '#mkpartsay'), /a part of it can be glossed by Parseh later: in the reader, gloss a stretch/, 'and the page says it can be later too');
  t.eq(await faint(t, '#mkpart,#mkown,#mkempty,.fieldnote,.qlab,.path span,.path em', 4.5), [], 'every word can be read on its ground');
  await t.press('#mkpart');
  await t.move(1000);
  t.eq(await path(t), '/books/persian/ketab-e-pare/reader/', 'the book is made and opens');
  t.eq([await t.shown('#rgbox'), await t.see(() => RGOWN.way), started(t)], [true, 'own', 0], 'on «gloss a stretch», by Parseh, with nothing begun');
  const chapter = '#rgbox .oltree > li.ol-ch', shut = () => t.see(s => { const li = [document.querySelector(s), ...document.querySelectorAll(s + ' li')].find(e => e.getAttribute('aria-expanded') === 'false' && e.getClientRects().length); if (li) li.querySelector(':scope > .olr > .oltw').setAttribute('data-open-me', ''); return !!li; }, chapter);
  for (let k = 0; k < 9 && await shut(); k++) { await t.press('[data-open-me]'); await t.see(() => document.querySelectorAll('[data-open-me]').forEach(e => e.removeAttribute('data-open-me'))); }
  await t.press(chapter + ' li.ol-p > .olr > .olt');
  await t.move(1500);
  t.has(await said(t, '#rgownest'), / for 2 sentences /, 'a paragraph picked: the time of its two sentences');
  await t.press(chapter + ' > .olr > .olk');
  await t.move(1500);
  t.has(await said(t, '#rgownest'), / for 4 sentences /, 'the chapter: of all four');
  t.eq(started(t), 0, 'and still nothing has begun');
});

const drawn = async (t, dark) => { const [r, g, b] = (await t.see(() => getComputedStyle(document.body).backgroundColor)).match(/\d+/g); t.eq(+r + +g + +b < 384, dark, 'the page is drawn in its theme'); };
adding('sense groups in a language with no dictionary here', 'book', {}, async t => {
  await book(t, 'de', 'Zwei Tage', 'Gestern bin ich mit meinem Freund in die große Bibliothek der Stadt gegangen.\n\nDann habe ich dort einige alte Bücher gekauft.', 'phrase');
  await t.press('#mkempty');
  await t.move(5000);
  const cut = await said(t, '#cutnote');
  for (const words of ['every sentence stayed one chunk', 'no German dictionary is installed', 'Settings → Reading help']) t.has(cut, words, 'the page says: ' + words);
  t.eq([await path(t), await t.count('#eresult a[href*="/reader/"]') > 0], ['/books/add/', true], 'and stays, with a link to the book');
  await t.open('/books/');
  t.has(await said(t, '[data-book="german/zwei-tage"][data-glossed]'), /^0 of \d+ chunks glossed$/, 'whose card says that nothing is glossed yet');
});
adding('sense groups in English, by its own words', 'book', {}, async t => {
  await book(t, 'en', 'One Day', 'Yesterday I went with my friend to the big library of the town.', 'phrase');
  await t.press('#mkempty');
  await t.move(5000);
  t.eq(await path(t), '/books/english/one-day/reader/', 'the book opens');
  t.ok(await t.count('main .pass.p2 .row') >= 3, 'its sentence cut', await t.count('main .pass.p2 .row'));
});

/* ---------------------------------------------------------------- the library's count */
const CARD = '[data-book="persian/names-fa"][data-glossed]';
adding('the library says how much of a book is glossed', 'library', {}, async t => {
  const count = async () => /^(\d+) of (\d+) chunks glossed$/.exec(await said(t, CARD)) || [], [, n, all] = await count();
  t.ok(+n >= 2 && +all > +n, 'a book\'s card says how many of its chunks are', [n, all]);
  await t.post('/books/persian/names-fa/reader/__edit/chunk', {index: +n, fields: {tr: 'x', en: 'yesterday I went'}});      // (its first chunks are the glossed ones: names-fa)
  await t.see(() => document.dispatchEvent(new Event('visibilitychange')));
  await t.move(2000);
  t.eq((await count()).slice(1), [String(+n + 1), all], 'one more glossed in the reader: come back to, the page counts it');
  t.has(await t.later('look at the library\'s file'), `${+n + 1} of ${all} chunks glossed`, 'and it is written into the page itself');
  await t.page.evaluate(() => localStorage.setItem('parseh_mode', 'mobile'));
  await t.open('/m/books/');
  t.has(await t.text('body'), `${+n + 1} of ${all} chunks glossed`, 'and so does the mobile shelf');
});

/* ---------------------------------------------------------------- a word cut nobody can propose */
adding('no analyzer: a Japanese chunk\'s words', 'book', {}, async t => {
  await book(t, 'ja', 'Kino', '昨日、友達と一緒に町の大きな図書館へ行きました。');
  await t.press('#mkempty');
  await t.move(5000);
  t.has(await path(t), /^\/books\/japanese\/kino\/reader\/$/, 'the book opens');
  await t.over('main .pass.p2 .row[data-c="0"] .fa');
  await t.press('#chpen', {scroll: false});
  t.eq([await t.shown('#chwords .ws-propose'), await said(t, '#chwords .ws-whynot')], [false, 'why no propose?'], 'nothing is proposed, and it can be asked why');
  await t.press('#chwords .ws-whynot');
  t.has(await said(t, '#chwords .ws-why'), /SudachiPy.*Packages this Parseh lacks/, 'it says which analyzer, and where it comes from');
  t.lacks(await said(t, '#chwords .ws-why'), 'pip ', 'with nothing to type in a terminal');
});

/* ---------------------------------------------------------------- a video, on the computer */
async function video(t, by, id, code, caps) {
  await t.press('#q1 .path[data-src="yt"]');
  await t.press(`#q2 .path[data-by="${by}"]`);
  await t.fill('#url', id);
  await t.choose('#lang', code);
  await t.fill('#transcript', caps);
}
for (const dark of [false, true]) adding('a video, and a part of it for Parseh' + (dark ? ', dark' : ''), 'video', {dark}, async t => {
  await drawn(t, dark);
  await video(t, 'own', 'https://www.youtube.com/watch?v=PtAb12Cd34E', 'fa', CAPS);
  await t.fill('#ov_title', 'A part only');
  await t.fill('#ov_channel', 'Nobody');
  t.has(await said(t, '#q2 .path[data-by="empty"]'), LATER, 'the way with no glosses says a part can be glossed later');
  t.has(await said(t, '#ownsay'), 'Parseh has dictionaries (bilingual).', 'the page says what Parseh has');
  t.eq([await t.shown('#emptypart'), await t.see(() => document.getElementById('emptypart').disabled)], [true, false], 'a part can be asked for');
  t.eq(await faint(t, '#emptypart,#empty,#ownsay', 4.5), [], 'every word can be read on its ground');
  await t.press('#emptypart');
  await t.move(1500);
  t.eq(await path(t), '/youtube/v/PtAb12Cd34E/', 'the video is made and opens');
  t.eq([await t.shown('#rgpanel'), await t.attr('#rgwayown', 'aria-pressed'), started(t)], [true, 'true', 0], 'on «gloss a stretch», by Parseh, with nothing begun');
  await below(t, '#segs .seg[data-i="0"] .fa');
  await t.press('#segs .seg[data-i="0"] .fa', {scroll: false});
  await t.move(1500);
  t.eq(await t.see(() => document.getElementById('rgfromt').value), '0:01', 'a caption pressed is where it begins');
  t.has(await said(t, '#rgownest'), / for 1 caption /, 'and its time is said');
  await t.type('#rgtot', '0:10');
  await t.key('Enter');
  await t.move(1500);
  t.eq(await t.see(() => [...document.querySelectorAll('#segs .seg.rgpick')].map(x => +x.dataset.i)), [0, 1, 2], 'a time typed for its end takes the caption it falls in');
  t.has(await said(t, '#rgto'), 'caption 2', 'which is named');
  t.has(await said(t, '#rgownest'), / for 3 captions /, 'and the time is of all three');
  t.eq(started(t), 0, 'and still nothing has begun');
});
adding('a video with no glosses, YouTube silent', 'video', {}, async t => {
  await video(t, 'empty', 'aB1cD2eF3gH', 'fa', CAPS);
  await t.press('#empty');
  await t.move(5000);
  t.has(await said(t, '#fetchnote'), /YouTube could not be reached.*video info/, 'the page says it has no title, and where it can be given');
  t.eq(await path(t), '/youtube/add/', 'and stays to say so');
  const v = (await t.later('look at the shelves'))['youtube/videos/persian/aB1cD2eF3gH/video.json'];
  t.eq([v.title, v.channel], ['aB1cD2eF3gH', 'Unknown channel'], 'the video is there, called by its address');
});
adding('a video with no glosses, YouTube there', 'video, YouTube there', {}, async t => {
  await video(t, 'empty', 'zH1cD2eF3gH', 'zh', '0:01\n昨天我和朋友一起去了城里的大图书馆。\n0:06\n我们买了几本书。\n');
  await t.press('#empty');
  await t.move(5000);
  t.eq(await path(t), '/youtube/v/zH1cD2eF3gH/', 'the video opens');
  const v = (await t.later('look at the shelves'))['youtube/videos/chinese/zH1cD2eF3gH/video.json'];
  t.eq([v.title, v.channel], ['图书馆', 'Zhongwen Channel'], 'with the title and the channel YouTube gives it');
  await hover(t, '.seg[data-i="0"] .w[data-j="0"]');
  await t.press('#cloud .mkedit', {scroll: false});
  t.eq([await t.shown('#cloud .ws-propose'), await said(t, '#cloud .ws-whynot')], [false, 'why no propose?'], 'with no analyzer of Chinese nothing is proposed, and it can be asked why');
  await t.press('#cloud .ws-whynot', {scroll: false});
  t.has(await said(t, '#cloud .ws-why'), /spacy-pkuseg and pypinyin.*Packages this Parseh lacks.*Word models/, 'it says which analyzers, and where they come from');
});

/* ---------------------------------------------------------------- a computer that cannot gloss, and a paired one that can */
const SENT_CAPS = '0:01\nسلام دنیا\n0:05\nخداحافظ دوست من\n', names = async (t, where, go) => { t.has(await said(t, where), /Study computer/, 'where it runs is asked, the paired computer among the places'); t.has(await said(t, go), 'gloss it on Study computer', 'and the button names it'); };
for (const what of ['book', 'video']) adding(`sent to a paired computer, a ${what}`, what + ', sent', {dark: what === 'video'}, async t => {
  if (what === 'book') await book(t, 'fa', 'Ketab-e ferestade', FA);
  else { await video(t, 'own', 'https://www.youtube.com/watch?v=SentAway024', 'fa', SENT_CAPS); await t.fill('#ov_title', 'Sent'); await t.fill('#ov_channel', 'Sent'); }
  await t.move(1500);
  const [where, go, part] = what === 'book' ? ['#mkownwhere', '#mkown', '#mkpart'] : ['#ownwhere', '#empty', '#emptypart'];
  await names(t, where, go);
  t.eq(await t.see(s => s.map(x => document.querySelector(x).disabled), [go, part]), [false, false], 'all of it or a part can be sent');
  await t.press(go);
  await t.move(3000);
  t.has(await path(t), what === 'book' ? /^\/books\/persian\/ketab-e-ferestade\/reader\/$/ : /^\/youtube\/v\/SentAway024\/$/, `the ${what} is made and opens`);
  t.eq((await t.later('what was asked of the paired computers')).length, 1, 'the job is sent');
  t.has(await said(t, '#rgnjob'), /sent/, 'and the page that opens knows it');
});
adding('sent to a paired computer, text into a book', 'book, sent', {}, async t => {
  await t.open('/books/add/?path=extend');
  await t.choose('#addinto', '/books/persian/names-fa');
  await t.fill('#aptext', 'او به خانه رفت.');
  await t.move(1500);
  await names(t, '#addownwhere', '#addown');
  await t.press('#addown');
  await t.move(3000);
  t.has(await said(t, '#ownstarted'), 'watch it in the reader', 'it is added, with the way to follow it');
  t.eq((await t.later('what was asked of the paired computers')).length, 1, 'the job is sent');
});
adding('text into a book, glossed here', 'book', {}, async t => {
  await t.open('/books/add/?path=extend');
  await t.choose('#addinto', '/books/persian/names-fa');
  await t.fill('#aptext', 'او به خانه رفت.');
  await t.move(1500);
  await t.press('#addown');
  await t.move(5000);
  t.has(await said(t, '#ownstarted'), 'Parseh is glossing what was added', 'it is added, and glossed');
});
adding('no computer that can', 'video, sent', {}, async t => {
  await t.later('no computer is paired');
  await t.reload();
  await t.press('#q1 .path[data-src="yt"]');
  await t.press('#q2 .path[data-by="own"]');
  await t.choose('#lang', 'fa');
  await t.move(1500);
  t.eq(await t.see(() => document.querySelector('#empty').disabled), true, 'with nothing here and nobody paired, Parseh\'s way cannot be pressed');
  await t.press('#q2 .path[data-by="empty"]');
  t.eq(await t.see(() => document.querySelector('#empty').disabled), false, '«start it empty», chosen after it, can');
});

/* ---------------------------------------------------------------- a device's own pages */
const step = t => t.see(() => (document.querySelector('#flow > [data-step].dk-current') || {}).id), next = t => t.press('#flow [data-dk=next]');
for (const [form, dark] of [['phone', false], ['phone', true], ['tablet', false]]) adding(`a video on a device, and a part of it for a computer: ${form}${dark ? ', dark' : ''}`, 'app/video', {form, dark, storage: {parseh_theme: dark ? 'dark' : 'light'}}, async t => {
  await drawn(t, dark);
  await t.press('.af-way[data-v=youtube]');
  await t.fill('#v-url', 'https://youtu.be/DvAb12Cd34E');
  await next(t);
  await t.choose('#v-lang', 'fa');
  await next(t);
  await t.fill('#v-tr', '0:00\nسلام، امروز می‌خواهیم درباره‌ی زندگی در تهران صحبت کنیم\n0:05\nاین یک ویدیوی کوتاه است\n');
  await next(t);
  t.eq([await step(t), await t.shown('#gl-parseh-li')], ['s-gl', true], 'a computer of the person\'s that can gloss it is offered');
  t.has(await said(t, '#gl .af-way[data-v=none]'), /gloss a stretch/, 'and with no glosses a part can be glossed later');
  await t.press('#gl .af-way[data-v=parseh]');
  t.eq(await step(t), 's-much', 'it asks how much');
  t.eq(await t.small('#s-much'), [], 'with answers large enough for a finger');
  await t.press('#much .af-way[data-v=part]');
  t.eq(await step(t), 's-own', 'a part: then the step that adds it');
  t.has(await said(t, '#own-say'), /pick the minutes.*Nothing is sent/, 'which says the part is picked in the player, and nothing is sent before');
  await next(t);
  await t.move(2000);
  t.eq(await step(t), 's-ready', 'it is added');
  t.has(await said(t, '#r-say'), 'gloss a stretch', 'and says where the part is picked');
  t.ok(await t.sideways() <= 0, 'nothing is wider than the screen', await t.sideways());
  await t.press('#r-open');
  await t.move(1500);
  t.eq([await path(t), await t.shown('#rgpanel'), started(t)], ['/youtube/v/DvAb12Cd34E/', true, 0], 'opened, the player has «gloss a stretch» up, and nothing was sent');
});

/* the .zip chosen as the system's own window would hand it over */
const zip = t => t.see(b64 => {
  const real = HTMLInputElement.prototype.click;
  HTMLInputElement.prototype.click = function () {
    if (this.type !== 'file') return real.call(this);
    HTMLInputElement.prototype.click = real;
    const d = new DataTransfer(); d.items.add(new File([Uint8Array.from(atob(b64), c => c.charCodeAt(0))], 'blank-fa.zip', {type: 'application/zip'}));
    this.files = d.files; this.dispatchEvent(new Event('change', {bubbles: true}));
  };
}, t.notes.zip);
async function brought(t) {
  await zip(t);
  await t.press('#choose');
  await t.move(1500);
  t.eq([await t.shown('#s-what'), await t.see(() => (document.querySelector('#w-title') || {}).textContent)], [true, 'Sara va baran a book'], 'the .zip is looked at (a wide screen has every step side by side, a narrow one goes on to this)');
  await next(t);
  await t.move(3000);
  t.eq([await step(t), await t.see(() => [...document.querySelectorAll('.dk-steps-why:not([hidden]), #flow .af-error:not([hidden])')].filter(e => e.getClientRects().length).map(e => e.textContent))], ['s-ready', []], 'and added, nothing refused');
}
for (const [form, dark] of [['phone', false], ['phone', true], ['tablet-sideways', false]]) adding(`a book with blank glosses brought to a device: ${form}${dark ? ', dark' : ''}`, 'app/book', {form, dark, storage: {parseh_theme: dark ? 'dark' : 'light'}}, async t => {
  await drawn(t, dark);
  await brought(t);
  t.has(await said(t, '#r-gsay'), /still blank\. Have Study computer gloss it/, 'it says they are blank, and names the computer that can gloss it');
  t.eq([await t.shown('#r-gall'), await t.shown('#r-gpart')], [true, true], 'all of it or a part');
  t.eq(await t.small('#s-ready'), [], 'each large enough for a finger');
  await t.press('#r-gpart');
  await t.move(1500);
  t.eq([await path(t), await t.shown('#rgbox')], ['/books/persian/blank-fa/reader/', true], 'a part: the reader opens with «gloss a stretch» up');
  t.has(await said(t, '#rgowngo'), /^gloss on Study computer/, 'its button names the computer it sends to');
  t.has(await said(t, '#rgownlead'), 'choose the computer that glosses it', 'and its words say the same');
  t.lacks(await said(t, '#rgownlead'), 'on this computer', 'never that this device does it');
  const b = await t.see(() => { const r = s => document.querySelector(s).getBoundingClientRect(), title = r('header .dk-bar-title'), at = document.elementFromPoint(title.left + title.width / 2, title.bottom - 4); return [r('#rgbox').top >= Math.round(r('header').bottom) - 1, r('#rgbox').bottom <= innerHeight + 1, !!at && !!at.closest('header')]; });
  t.eq(b, [true, true, true], 'the sheet begins under the header, whose title can be read, and ends in the window');
  t.eq(started(t), 0, 'and nothing was sent');
});
adding('a book with blank glosses, and no computer to gloss it', 'app/book, no computer', {form: 'phone'}, async t => {
  await brought(t);
  t.has(await said(t, '#r-gsay'), /still blank.*No paired computer/, 'it says so');
  t.eq(await t.count('#r-gpart'), 0, 'and offers nothing');
});

/* ---------------------------------------------------------------- a card the deck already has */
for (const form of ['desk', 'mobile']) page('a card made twice from a video, ' + form, {scene: 'names/video', form, cookies: {parseh_mode: 'browser'}, storage: {parseh_mode: 'browser'}, refusals: [...NO_SOUND, NO_WAVE, /anki\/cards$/], expect: [/^logged: Blocked script execution in 'about:srcdoc'/]}, async t => {      // (the second time the deck answers 409: it has it)
  await youtube(t);
  await t.open(t.notes.thing);
  const word = '.seg[data-i="1"] .w[data-j="0"]', cards = async () => (await t.later('look at the cards'));
  const sheet = async () => {
    if (form === 'desk') { await t.page.mouse.move(2, 2); await t.settle(); await hover(t, word); } else { await below(t, word); await t.press(word, {scroll: false}); }
    await t.press('#cloud .mkcard', {scroll: false});
    if (await t.see(() => document.getElementById('adeck').value === '')) await t.fill('#adecknew', 'Mots');
    await t.fill('#aen', 'a meaning');
    await t.press('#asave');
    await t.move(500);
  };
  await sheet();
  t.eq([await cards(), await t.shown('#anki')], [1, false], 'the first is saved, and its sheet closes');
  await t.move(3000);
  await sheet();
  t.has(await said(t, '#astat'), /already in “Mots”.*add it again/, 'the second time it says the deck has it');
  t.eq([await cards(), await said(t, '#asavelab')], [1, 'add it again'], 'and saves nothing until it is asked again');
  await t.press('#asave');
  await t.move(500);
  t.eq([await cards(), await t.shown('#anki')], [2, false], 'asked, there are two');
});

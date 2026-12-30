// SPDX-License-Identifier: GPL-3.0-or-later
/* Settings -> Pictograms (ARASAAC) (lib/arasaacpage.py) as a person meets it: whose pictures they are and what they cost before
   anything is fetched, the fetch with its bar and its Stop, a host that fails, taking away, adding, another size, Update, the
   pictures of a Words pack only.  ARASAAC's two hosts are the scene's (scenes/settings.py).  What the server answers, to whom,
   is fn/settings-pictograms.py. */
import { page } from '../stage.mjs';

const SC = 'settings/pictograms, ', flat = s => (s || '').replace(/\s+/g, ' ');
const say = async (t, sel) => flat(await t.text(sel));
const at = (name, scene, o, fn) => page('pictograms: ' + name, {scene: SC + scene, form: 'desk', open: true, ...o}, fn);
/* the page looks again once a second: `n` seconds of it */
const later = async (t, n = 1) => { for (let i = 0; i < n; i++) await t.move(1000); await t.settle(); };

at('before anything is fetched', 'none', {}, async t => {
  const body = await say(t, '#ar'), pos = s => body.toLowerCase().indexOf(s.toLowerCase());
  t.ok(pos('Whose pictures these are') >= 0 && pos('Whose pictures these are') < pos('What to fetch'), 'whose pictures these are comes before what to fetch');
  t.has(body, 'The pictographic symbols used are the property of the Government of Aragón and have been created by Sergio Palao for ARASAAC (http://www.arasaac.org), that distributes them under Creative Commons License BY-NC-SA.', 'the credit is ARASAAC’s sentence, word for word');
  t.has(body, 'Not for sale.', 'not for sale is said plainly');
  t.has(body, 'a document that holds them is for sharing as it is, credit and all, and never for selling', 'and what it means for a document');
  const links = await t.see(() => [...document.querySelectorAll('#ar .about a')].map(a => a.getAttribute('href') + ' ' + (a.rel || '')));
  t.has(links, 'https://arasaac.org/terms-of-use noopener', 'the terms are linked');
  t.has(links, 'https://creativecommons.org/licenses/by-nc-sa/4.0/ noopener', 'and the licence');
  t.ok(links.some(l => /studio\/pictograms/.test(l)), 'and the guide', links);

  const langs = await t.see(() => [...document.querySelectorAll('#ar .lang')].map(e => ({code: e.dataset.lang, no: e.classList.contains('no'),
    ticked: !!(e.querySelector('input') || {}).checked, says: e.innerText.replace(/\s+/g, ' ')})));
  const lang = c => langs.find(l => l.code === c) || {says: ''};
  t.eq([langs[0].code, langs.filter(l => l.ticked).map(l => l.code)], ['en', ['en']], 'English is first, and the only one ticked');
  t.eq(langs.filter(l => !l.no).map(l => l.code).filter(c => 'fa ar it fr de tr es zh ca'.split(' ').includes(c)).sort(), 'ar ca de es fa fr it tr zh'.split(' '), 'the languages ARASAAC has words in can be ticked');
  t.has(lang('ja').says, 'ARASAAC has no words in this language', 'Japanese is said not to be offered, and why');
  t.has(lang('hi').says, 'ARASAAC has almost no words in this language yet: only one, too few to be offered', 'and Hindi, in words');
  t.has(lang('en').says, '26,578 words, naming every pictogram · 7.6 MB to fetch', 'English says how many words, what they name and what they cost');
  t.has(lang('tr').says, '2,783 words, naming 2,656 of 13,829 pictograms', 'Turkish is honest about how few it has');

  t.eq(await t.see(() => [...document.querySelectorAll('input[name=px]')].map(e => e.value + (e.checked ? ' chosen' : ''))), ['300 chosen', '500'], 'two sizes, 300 pixels to start with');
  const plan = await say(t, '.plan');
  t.has(plan, '166 MB to fetch — 7.6 MB of word lists and 13,829 pictures at 300 pixels, about 159 MB', 'what it all costs is said before the button');
  t.has(plan, 'takes about 12 minutes, one picture at a time · kept as about 162 MB', 'and how long it takes, and what it keeps');
  t.eq(await t.see(() => [...document.querySelectorAll('#ar .go-row button')].map(b => b.getAttribute('aria-label') + (b.disabled ? ' (dead)' : ''))), ['Get it: the pictograms'], 'one button, Get it, alive');
  t.eq(await t.count('[data-lock]'), 0, 'nothing is locked');
  t.has(await say(t, '.whomay'), 'any device let in', 'who may is said');
  t.has(await say(t, 'main .foot'), 'It comes from api.arasaac.org (the words) and static.arasaac.org (the pictures) and from nowhere else', 'and where it comes from');
  t.eq(await say(t, '.band .n'), '0 MB', 'nothing is kept yet');
});

at('what it costs follows a tick and a size', 'none', {}, async t => {
  await t.press('#lang-es'); await t.settle();
  t.has(await say(t, '.plan'), '174 MB to fetch — 16 MB of word lists', 'a language more adds its list');
  t.eq(await t.see(() => document.activeElement.id), 'lang-es', 'the keyboard stays on the box ticked');
  await t.press('#lang-es'); await t.press('input[value="500"]'); await t.settle();
  t.has(await say(t, '.plan'), '13,829 pictures at 500 pixels, about 3', 'the larger pictures cost about twice as much');
  await t.press('input[value="300"]'); await t.press('#lang-en'); await t.settle();
  t.has(await say(t, '.plan'), '159 MB to fetch', 'with no list ticked only the pictures remain');
  t.eq(await t.see(() => document.querySelector('#ar [data-get]').disabled), true, 'and with nothing ticked there is nothing to get');
});

at('the fetch, its bar, and its end', 'a slow host', {}, async t => {
  await t.press('#ar [data-get]'); await later(t, 3);
  const row = await say(t, '[data-row="job"]'), n = +(/(\d+) of 60 pictures/.exec(row) || [0, 0])[1];
  t.has(row, 'Fetching the pictograms', 'the row says what it is doing');
  t.ok(n > 0 && n < 60, 'in pictures, out of the number there are', row);
  t.eq(await t.see(() => [document.querySelectorAll('#ar input:not(:disabled)').length, document.querySelectorAll('#ar [data-get]').length, document.querySelectorAll('[data-stop]').length]),
    [0, 0, 1], 'the choices are shut, there is no second Get it, and there is a Stop');
  const bar = +(await t.attr('[role=progressbar]', 'aria-valuenow'));
  await later(t, 5);
  t.ok(+(await t.attr('[role=progressbar]', 'aria-valuenow')) > bar, 'the bar moves', bar);
  await later(t, 30);
  t.has(await say(t, '[data-row="whole"]'), 'Installed', 'then they are installed');
  t.has(await say(t, '[data-row="whole"]'), '60 of 60 pictures · 300 pixels', 'all of them, at the size asked');
  t.has(await say(t, '#ar'), 'Fetched 15 January 2026', 'with the day');
  t.eq(await t.see(() => ['[data-update]', '[data-remove-all]', '[data-get]', '.lang[data-lang=en] [data-remove-lang]', '#lang-fr:not(:disabled)'].map(s => document.querySelectorAll('#ar ' + s).length)),
    [1, 1, 0, 1, 1], 'Update and Remove… are offered, no Get it, and another language can be ticked');
  t.eq(await t.later('what was asked'), {list: 1, picture: 60, 'only if newer': 0}, 'one list was asked for, and each picture once');
});

at('Stop by the keyboard', 'a slow host', {}, async t => {
  await t.see(() => document.querySelector('#ar [data-get]').focus());
  await t.key('Enter'); await later(t, 3);
  t.ok(await t.see(() => !!document.activeElement && document.querySelector('#ar').contains(document.activeElement)), 'the keyboard stays in the page while its button is drawn away');
});

at('one lost answer does not end the looking', 'a slow host', {}, async t => {
  await t.press('#ar [data-get]'); await later(t, 3);
  const hold = t.holdAnswer(/POST .*arasaac\/state/, {lose: 'after'});
  await t.move(1000); await t.settle(); hold.open = false; await hold.go();
  await later(t, 45);
  t.has(await say(t, '[data-row="whole"]'), 'Installed', 'the page looked again, and saw the end');
});

at('a press that never arrives', 'none', {}, async t => {
  const hold = t.holdAnswer(/POST .*arasaac\/get/, {lose: 'before'});
  await t.press('#ar [data-get]'); await hold.go(); await t.settle();
  t.has(await say(t, '#ar .ask'), 'The server did not answer.', 'it says so');
  t.eq(await t.see(() => document.querySelector('#ar [data-get]').disabled), false, 'and the button is there to press again');
});

at('taking away', 'here', {}, async t => {
  await t.press('.lang[data-lang=fr] [data-remove-lang]');
  t.has(await say(t, '.lang[data-lang=fr] .ask'), 'Remove the French words?', 'one language’s words: it asks first');
  t.has(await say(t, '.lang[data-lang=fr] .ask'), 'the pictures stay', 'and says what stays');
  await t.press('.ask [data-cancel]');
  t.eq(await t.count('.lang[data-lang=fr] [data-remove-lang]'), 1, 'Keep it keeps them');
  await t.press('.lang[data-lang=fr] [data-remove-lang]'); await t.press('.ask [data-yes-lang]'); await later(t);
  t.eq(await t.count('#lang-fr'), 1, 'Remove takes them, and French can be ticked again');
  t.has(await say(t, '[data-row="whole"]'), '20 of 20 pictures', 'the pictures are all here');
  await t.press('[data-remove-all]');
  t.has(await say(t, '.ask'), 'Remove all the pictograms?', 'everything: it asks first');
  await t.press('.ask [data-cancel]');
  t.has(await say(t, '[data-row="whole"]'), 'Installed', 'Keep it keeps it');
  await t.press('[data-remove-all]'); await t.press('.ask [data-yes-all]'); await later(t);
  t.eq([await t.count('#ar [data-get]'), await say(t, '.band .n')], [1, '0 MB'], 'Remove takes it all, and the page is as it was');
});

at('a language more, and another size', 'English here', {}, async t => {
  await t.press('#lang-fr'); await t.settle();
  t.eq(await t.texts('#ar [data-get]'), ['Add the language ticked'], 'the button says what it fetches');
  t.has(await say(t, '.plan'), '6.8 MB to fetch — 6.8 MB of word lists.', 'which costs its list and no pictures');
  await t.press('#ar [data-get]'); await later(t, 3);
  t.has(await say(t, '.lang[data-lang=fr]'), 'installed', 'the French words come');
  t.eq(await t.count('[data-remove-lang]'), 2, 'and both languages can be taken away');
  t.eq(await t.later('what was asked'), {list: 1, picture: 0, 'only if newer': 0}, 'one list was asked for and no picture');
  await t.press('input[value="500"]'); await t.settle();
  t.eq(await t.see(() => [...document.querySelectorAll('#ar .go-row button')].map(b => b.textContent)), ['Fetch again at 500 pixels…', 'Remove…'], 'another size changes the button, and Update is not beside it');
  t.has(await say(t, '.plan'), '20 pictures at 500 pixels', 'every picture is counted');
  t.has(await say(t, '.plan'), 'The pictures that are here are replaced', 'and said to be replaced');
  await t.press('[data-resize]');
  t.has(await say(t, '.ask'), 'Fetch every picture again at 500 pixels? 20 pictures are replaced', 'it asks first');
  await t.press('.ask [data-cancel]');
  t.has(await say(t, '[data-row="whole"]'), '300 pixels', 'Keep what is here keeps them');
  await t.press('[data-resize]'); await t.press('.ask [data-yes-size]'); await later(t, 10);
  t.has(await say(t, '[data-row="whole"]'), '20 of 20 pictures · 500 pixels', 'every picture is here again at 500');
  t.eq(await t.later('what was asked'), {list: 0, picture: 20, 'only if newer': 0}, 'each was asked for, and no list');
});

at('Update', 'English here, each picture slow', {}, async t => {
  await t.later('three pictograms changed');
  await t.press('[data-update]'); await later(t, 2);
  t.has(await say(t, '[data-row="job"]'), 'Looking for what has changed', 'the row says what it is doing');
  t.has(await say(t, '[data-row="job"]'), 'of 3 pictures', 'and counts three, not all of them');
  await later(t, 20);
  t.has(await say(t, '[data-row="whole"]'), 'Installed', 'then it is installed');
  t.has(await say(t, '[data-row="whole"]'), '20 of 20 pictures', 'one new, one gone');
  t.eq(await t.later('what was asked'), {list: 1, picture: 3, 'only if newer': 2}, 'only what a record named was asked for, the two here only if newer');
});

at('a folder another Parseh made', "another Parseh's", {}, async t => {
  t.has(await say(t, '[data-row="whole"]'), 'Made by another Parseh', 'it says so');
  t.has(await say(t, '[data-row="whole"]'), 'press Get it to make it again, or remove it', 'and the two ways out');
  t.eq([await t.count('#ar [data-get]'), await t.count('#ar [data-remove-all]')], [1, 1], 'which are both there');
});

at('fetched before the categories', 'before categories', {}, async t => {
  t.has(await say(t, '#ar'), 'press Update to get them', 'the page says how to get them');
  t.eq(await t.count('#ar [data-words]'), 0, 'with no Words button where no pack names a pictogram');
  await t.press('[data-update]'); await later(t, 10);
  t.lacks(await say(t, '#ar'), 'press Update to get them', 'and Update brings them');
});

/* the drawing: a computer's window and a telephone, where the lines fold and a finger presses (one look each; the rest of the
   door is drawn the same on both) */
for (const [form, scene] of [['desk', 'here'], ['mobile', 'here, let in']])
  at(`${form}: it fits`, scene, {form}, async t => {
    t.eq(await t.sideways(), 0, `${form}: no sideways scroll`);
    t.eq(await t.see(() => [...document.querySelectorAll('#ar *')].filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.right > document.documentElement.clientWidth + 1 || r.left < -1); }).map(e => e.tagName + '.' + e.className)), [], `${form}: nothing is wider than the page`);
    if (form === 'desk') return;
    t.has(await say(t, '.band .who'), 'let in over the Wi-Fi. You may get, update, stop and remove anything on this page.', 'mobile: it says where you are and that you may');
    t.eq(await t.see(() => [...document.querySelectorAll('#ar button, #ar .pickline, #ar .size label')].map(e => [e.textContent.trim().slice(0, 24), Math.round(e.getBoundingClientRect().height)]).filter(x => x[1] && x[1] < 44)), [], 'mobile: every button and every box’s line is a finger tall');
  });

at('Stop keeps what came, and Start again fetches the rest', 'a slow host', {}, async t => {
  await t.press('#ar [data-get]'); await later(t, 6);
  await t.press('[data-stop]'); await later(t, 16);              // (the piece looks every 15 s while nothing it knows of runs)
  const piece = await say(t, '#ar-left [data-task-state="stopped"]'), here = +(/Stopped: (\d+) of 60 are here and are kept/.exec(piece) || [0, 0])[1];
  t.ok(here > 0 && here < 60, 'it says how many are here and kept', piece);
  t.lacks(piece, 'The last try stopped', 'it is not called a failure');
  t.eq(await say(t, '#ar-left .ptask-name'), 'The ARASAAC pictograms', 'the piece is named');
  t.eq(await t.see(() => [...document.querySelectorAll('#ar-left button')].map(b => b.textContent)), ['Start again', 'Close'], 'Start again, or Close');
  t.eq(await t.count('#ar-left progress.ptask-bar'), 1, 'with its bar');
  const body = await say(t, '#ar');
  t.has(await say(t, '[data-row="whole"]'), 'Part of it is here', 'the page says part of it is here');
  t.has(await say(t, '[data-row="whole"]'), here + ' of 60 pictures', 'and counts what the piece counts');
  t.has(await say(t, '.plan'), here + ' pictures are here already', 'and so does what it costs');
  t.lacks(body, 'You stopped it', 'it is said in one place');
  t.eq(await t.count('#ar [data-get]'), 0, 'with one Start again');
  await t.later('what was asked');
  await t.press('#ar-left [data-task-do="go-on"]'); await later(t, 60);
  t.has(await say(t, '[data-row="whole"]'), 'Installed', 'Start again finishes it');
  t.eq((await t.later('what was asked')).picture, 60 - here, 'fetching only the pictures that were not here');
  t.eq(await t.count('#ar-left [data-task]'), 0, 'and the piece is empty');
});

at('a host that fails', 'none', {}, async t => {
  await t.later('the hosts fail');
  await t.press('#ar [data-get]'); await later(t, 90);
  const why = await say(t, '#ar-left [data-task-state="failed"]');
  t.ok(/the pictures' host said it was busy \(500\), after \d+ tries/.test(why), 'a sentence says what happened', why);
  t.lacks(why, 'Traceback', 'and nothing of the program\'s');
  t.has(why, 'Start again goes on from there', 'and what to do');
  t.lacks(await say(t, '#ar'), 'The last try stopped', 'said once');
  t.eq((await t.texts('#ar [data-get]')).filter(x => /Start again/.test(x)), [], 'with one Start again');
  await t.later('the hosts answer again');
  await t.press('#ar-left [data-task-do="go-on"]'); await later(t, 60);
  t.has(await say(t, '[data-row="whole"]'), 'Installed', 'and Start again finishes it');
});

at('the pictures of a Words pack only', 'a Words pack', {}, async t => {
  t.has(await say(t, '#ar [data-words]'), 'Pictures for Words only · 3 pictures', 'a button of its own says how many');
  t.eq(await t.count('#ar [data-get]'), 1, 'beside Get it');
  await t.press('#ar [data-words]'); await later(t, 20);
  const whole = await say(t, '[data-row="whole"]');
  t.has(whole, 'pictures for Words only: 3 of 3 pictograms', 'the three come, said as what they are');
  t.lacks(whole, 'Part of it is here', 'and are never called a part');
  t.has((await t.texts('#ar [data-get]')).join(), 'Get every pictogram', 'getting them all is a button of its own');
  const asked = await t.later('what was asked');
  t.eq([asked.list, asked.picture], [0, 3], 'no whole word list was asked for');
  await t.later('a Words pack');
  await t.press('[data-words-update]'); await later(t, 20);
  t.has(await say(t, '[data-row="whole"]'), '4 of 4 pictograms', 'Update fetches the one a pack added');
  await t.open('/settings/');
  t.has(await say(t, 'a.door[href="/settings/arasaac/"]'), 'pictures for Words only: 4', 'and Settings says it the same way');
});

at('what Settings and the licences page say of them', 'here', {}, async t => {
  await t.open('/settings/');
  const card = await say(t, 'a.door[href="/settings/arasaac/"]');
  t.has(card, '20 pictograms', 'Settings says how many are here');
  t.eq(await t.see(() => [...document.querySelectorAll('a.door[href="/settings/arasaac/"] *')].filter(e => !e.children.length).map(e => e.textContent.trim()).filter(x => /^[a-z]{2}$/.test(x))), ['en', 'fr'], 'and in which languages');
  await t.open('/licences/');
  t.has(await say(t, 'main.notices'), 'The pictographic symbols used are the property of the Government of Aragón', 'the licences page has the credit');
  t.eq(await t.see(() => ['https://creativecommons.org/licenses/by-nc-sa/4.0/', '/settings/arasaac/'].map(h => !!document.querySelector(`main.notices a[href="${h}"]`))), [true, true], 'with the licence and the door linked');
});

at('what Settings says of them before', 'none', {}, async t => {
  await t.open('/settings/');
  const card = await say(t, 'a.door[href="/settings/arasaac/"]');
  for (const [said, what] of [['Pictograms (ARASAAC)', 'a card for them'], ['any device let in', 'which says who may'], ['not installed', 'and that there are none']]) t.has(card, said, what);
});

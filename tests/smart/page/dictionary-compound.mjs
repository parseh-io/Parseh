// SPDX-License-Identifier: GPL-3.0-or-later
/* THE CLOUD OF A PHRASE NOBODY GLOSSED, ON A COMPUTER: an entry of several words first (lib/lookup.py in_context; in the app:
   page/reader-vocab.mjs), and what is said where nothing is set up to look a word up (lib/written.js: the entries that come
   with Parseh are no dictionary). */
import { page } from '../stage.mjs';
import { film, PLAYER } from './dictionary-kit.mjs';
/* global setHover, DICT, dictSwitch, dictBtn */

for (const [what, at, heads] of [['book', '.p1 [data-c="0"]', ['old man', 'the', 'old', 'man']], ['video', '#segs .seg[data-i="0"] .w[data-j="0"]', null]])
  page(`cloud: an entry of several words, a ${what}, on a computer`, {scene: 'dictionary-compound/' + what, refusals: PLAYER.refusals, storage: PLAYER.storage}, async t => {
    if (what === 'video') await film(t);
    await t.open(t.notes.path);
    if (what === 'book') { await t.see(() => { setHover(true); if (!DICT.on) dictSwitch(DICT, dictBtn, 'dict', true); }); await t.settle(); await t.over(at); }
    else { await t.see(s => document.querySelector(s).scrollIntoView({block: 'end'}), at); await t.settle(); const {x, y} = await t.at(at); await t.page.mouse.move(x, y); await t.settle(); }
    const drawn = await t.see(() => [...document.querySelector('#cloud .ddict').children].map(x => { const k = ['dcpd', 'dalone', 'dw'].find(c => x.classList.contains(c)); return k && [k, k === 'dalone' ? x.textContent.trim() : x.querySelector('.dwd').firstChild.textContent.trim()]; }).filter(Boolean));
    t.eq(drawn.slice(0, 2).map(d => d[0]), ['dcpd', 'dalone'], 'the entry of several words first, then the words one by one');
    t.eq(drawn[1][1], 'each word alone', 'said so');
    t.eq(drawn.filter(d => d[0] === 'dcpd').length, 1, 'it is there once');
    t.all(drawn.slice(2), d => d[0] === 'dw', 'and nothing but words after it');
    if (heads) t.eq(drawn.filter(d => d[0] !== 'dalone').map(d => d[1].toLowerCase()), heads, 'which are the phrase\'s');
    const said = await t.see(() => [...document.querySelectorAll('#cloud .dw:not(.dcpd) .dhead2')].map(h => h.textContent.trim().replace(/\s+/g, ' ')));
    t.ok(!said.some(h => h.startsWith(drawn[0][1])), 'none of which says the entry again', said);
    const b = await t.box('#cloud'); t.ok(b.left >= 0 && b.right <= b.W + .5, 'the cloud is inside the window', b);
  });

page('cloud: nothing set up to look a word up', {scene: 'dictionary-compound/book', refusals: PLAYER.refusals}, async t => {
  await t.open(t.notes.path);
  const src = await t.see(() => fetch('/lib/written.js').then(r => r.text()));
  const draw = (o, rows, lang, opt, how = '') => t.see(([src, o, rows, lang, opt, how]) => {
    const was = document.getElementById('whole'); if (was) was.remove(); document.body.insertAdjacentHTML('beforeend', '<div class="dict m-dict" id="whole"></div>'); document.documentElement.toggleAttribute('data-app', false); if (how === 'app') document.documentElement.setAttribute('data-app', '1');
    delete window.ParsehWritten; new Function('MT', src)(how === 'mt' ? {ready: true} : undefined);
    const whole = document.getElementById('whole'), j = {ok: true, available: false, corpus_available: false, written_available: true, help: true, written_source: {name: 'Written entries (AI model)', by: 'a model', licence: 'CC BY-SA 4.0'},
      written_rows: rows ? [{word: 'घर', i: 0, written: [{id: 'w1', headword: 'घर', pos: 'noun', meaning: 'house', explained_in: 'en'}]}] : [], ...o};
    if (how === 'inner') { const d = document.createElement('div'); whole.appendChild(d); window.ParsehWritten.attach(d, j, lang, opt); }
    window.ParsehWritten.attach(whole, j, lang, opt); if (how === 'twice') window.ParsehWritten.attach(whole, j, lang, opt);
    const h = [...whole.querySelectorAll('[data-set-up]')], w = [...whole.querySelectorAll('[data-written]')], a = h[0] && h[0].querySelector('a');
    return {says: h.map(x => x.textContent.replace(/ words up.*/, '')), first: !!h[0] && whole.firstElementChild === h[0], to: a ? a.getAttribute('href') : null, written: w.length, bare: whole.querySelectorAll(':scope > .dnone').length};
  }, [src, o, rows, lang, opt, how]);
  const set = {says: [], first: false, to: null, written: 0, bare: 0}, not = name => ({...set, says: ['Nothing is set up to look ' + name], first: true, to: '/settings/reading-help/'});
  t.eq(await draw({}, true, {code: 'hi', name: 'Hindi'}, {mt: false}), {...not('Hindi'), written: 1}, 'an entry that came with Parseh, and no dictionary: first it says that nothing is set up, and where');
  t.eq(await draw({}, false, {code: 'hi', name: 'Hindi'}, {mt: false}), not('Hindi'), 'no such entry either: the same');
  t.eq(await draw({}, false, {code: 'hi'}, {mt: false, name: 'Hindi'}), not('Hindi'), 'the language named by who asks, as the player does');
  t.eq(await draw({available: true}, true, {code: 'fa', name: 'Persian'}, {mt: false}), {...set, written: 1}, 'a dictionary: nothing of the sort');
  t.eq(await draw({corpus_available: true}, false, {code: 'fa', name: 'Persian'}, {mt: false}), set, 'translated sentences: nothing of the sort');
  t.eq(await draw({}, false, {code: 'tr', name: 'Turkish'}, {mt: true}), set, 'a translator: nothing of the sort');
  t.eq(await draw({}, false, {code: 'ja', name: 'Japanese'}, undefined, 'mt'), set, 'the page\'s own translator, which an older reader does not name: nothing of the sort');
  t.eq(await draw({}, true, {code: 'ar', name: 'Arabic'}, {mt: false}, 'twice'), {...not('Arabic'), written: 1}, 'drawn twice, it says it once');
  t.eq((await draw({}, true, {code: 'ar', name: 'Arabic'}, {mt: false}, 'inner')).says.length, 1, 'and once where a part was drawn before the whole');
  t.eq((await draw({}, true, {code: 'hi', name: 'Hindi'}, {mt: false}, 'app')).to, '/m/settings/reading/', 'in the app, where the device\'s own page is');
  const e = (id, headword, pos, meaning) => ({id, headword, pos, meaning, explained_in: 'en'});
  await draw({written_rows: [{word: '困る', i: 0, written: [e('a', '困る', 'verb', 'to be pressed for'), e('b', '困る', 'verb', 'to be at a loss'), e('c', '困る', 'noun', 'trouble'), e('d', '困り', 'noun', 'a worry')]}]}, true, {code: 'ja', name: 'Japanese'}, {mt: false});
  t.eq(await t.texts('#whole [data-written-id]'), ['困る verb — to be pressed for', '— to be at a loss', 'noun — trouble', '困り noun — a worry'], 'a word\'s second entry stands under it: the word said once, and what it is only where that is another');
});

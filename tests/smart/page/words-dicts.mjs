// SPDX-License-Identifier: GPL-3.0-or-later
/* "IN THE DICTIONARY": the entries a pack keeps of a word (lib/words.js, lib/wordpage's door `entries`): under an answered exercise, in the cloud of
   a word, on the word's page, in Add a word.  Never before the answer. */
import { page } from '../stage.mjs';
import { current } from '../../lib/words_answer.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-dicts/' + scene, form, open: true, refusals: [/\/mt\/synonyms/]});
const S = '#study-stage ', AFTER = '[data-wd-dicts-after]', CLOUD = '[data-wd-cloud]', ASKED = S + '[data-wd-sentence] .wd-asked, ' + S + '[data-wd-sentence] [data-wd-asked]';
const THIS = ' [data-wd-dl="this"] .wd-dl-t', flat = x => x.replace(/\s+/g, ' ').trim();
const wrong = async t => {
  if (await t.shown('#btn-show')) return t.press('#btn-show');
  if (await t.shown(S + '.ex-option')) await t.press(S + '.ex-option[data-correct="0"]');
  else for (const f of ['.ex-typed-input', '.ex-translate-input', 'textarea']) if (await t.shown(S + f)) { await t.fill(S + f, 'zzz'); break; }
  await t.press('#btn-check');
};
const entries = (t, q) => t.get('/words/api/entries?' + q).then(async d => ({...d, text: flat(await t.see(h => { const e = document.createElement('div'); e.innerHTML = h; return e.textContent; }, d.html))}));

/* what the block says, word by word */
page('dicts: the entries of a word', at('the pair'), async t => {
  let d = await entries(t, 'code=it&gloss=en&key=cane&card=dog');
  t.has(d.text, /^In the dictionary.*dog this card’s meaning/, 'cane: under "In the dictionary", its meaning marked');
  t.eq([d.html.match(/data-wd-dent=/g).length, /<summary>2 more entries<\/summary>/.test(d.html), d.html.indexOf('data-wd-dent="201"') < d.html.indexOf('data-wd-dent="202"')], [5, true, true], 'five entries, the card\'s first, the last two folded');
  t.has(d.text, 'Wiktionary, extracted by kaikki.org (wiktextract) · CC BY-SA 4.0', 'with the source and its licence');
  t.has(d.text, '(figuratively, derogatory)', 'and how a meaning is used');
  d = await entries(t, 'code=it&gloss=en&key=banca&card=bank');
  t.eq([/bank \(financial institution\) this card’s meaning/.test(d.text), /bench, seat also taught · a unit of its own/.test(d.text)], [true, true], 'banca as a bank: that line marked, the bench said to be taught too');
  t.eq([/class="wd-dl wd-dl-stale"><span class="wd-dl-tags">\(dated\)/.test(d.html), /more entries/.test(d.html)], [true, false], 'an old meaning is set back, and two entries fold nothing');
  d = await entries(t, 'code=it&gloss=en&key=banca&card=bench');
  t.eq([/bench, seat this card’s meaning/.test(d.text), /bank \(financial institution\) also taught/.test(d.text)], [true, true], 'as a bench: the other way round');
  d = await entries(t, 'code=it&gloss=en&key=gatto&card=cat');
  t.has(d.text, /Not in the dictionary: this card’s meaning, “cat”, comes from \d+ translated sentences?\./, 'a meaning that no entry has: it says where it comes from');
  t.eq([d.text.includes('tomcat'), d.html.includes('data-wd-dl=')], [true, false], 'and marks no line');
  d = await entries(t, 'code=it&gloss=en&key=cane');
  t.eq([/dog taught/.test(d.text), d.text.includes('this card')], [true, false], 'without a card a meaning is only "taught"');
  t.has((await entries(t, 'code=it&gloss=en&key=cane&asked=1')).text, 'dog this card’s meaning', 'a card of the whole word: its line marked');
  d = await entries(t, 'code=it&gloss=en&key=uva&asked=1');
  t.eq([/Grapes this card’s meaning/.test(d.text), /raisin this/.test(d.text)], [true, false], 'a word taught by its gloss: the line that says the same');
  for (const [q, what] of [['code=it&gloss=en&key=pane&card=bread', 'a word with no entries'], ['code=en&gloss=fa&key=dog&card=dog', 'an older pack']]) t.eq((({ok, has, html}) => [ok, has, html])(await entries(t, q)), [true, false, ''], what + ': nothing, and no error');
});
page('dicts: the entries of a word that is opened', at('the pair'), async t => {
  const look = (text, more, code = 'it', gloss = 'en') => t.post('/words/api/look', {code, gloss, text, ...more});
  const of = d => (d.entries_html || '').replace(/<[^>]+>/g, '').replace(/&rsquo;/g, '’').replace(/\s+/g, ' ');
  let d = await look('cane', {closed: 'cane'});
  t.eq([d.state, d.entries_html], ['closed', undefined], 'none while the exercise asks it');
  d = await look('cane', {key: 'cane', closed: '', card: {key: 'cane', trans: 'dog'}});
  t.eq([/dog this card’s meaning/.test(of(d)), d.entries_said], [true, true], 'after it: with its meaning marked, which is then said once');
  d = await look('gatto', {key: 'gatto', closed: '', card: {key: 'gatto', trans: 'cat'}});
  t.eq([!!d.entries_html, !!d.entries_said], [true, false], 'a meaning the dictionary has not is kept beside them');
  t.has(of(await look('cane', {key: 'cane', closed: '', card: {key: 'gatto', trans: 'cat'}})), 'dog taught', 'on another word\'s card nothing is "this card\'s"');
  d = await look('dog', {key: 'dog', closed: ''}, 'en', 'fa');
  t.eq([d.ok, d.entries_html], [true, undefined], 'an older pack: as before');
});

/* under every type of exercise */
for (const [scene, form, line] of [['cane 5', 'desk', 'dog'], ['banca 5', 'mobile', 'bank (financial institution)'], ['cane 1', 'desk', 'dog'], ['gatto 2', 'mobile', ''], ['cane 4', 'desk', 'dog'], ['ja 3', 'desk', 'dog'], ['fa 6', 'mobile', 'bread'], ['en 9', 'desk', 'correre']])
  page('dicts: under an answered exercise, ' + scene, at(scene, form), async t => {
    const asked = t.asked.filter(a => a.path.includes('/words/api/entries'));
    t.eq([(await current(t)).form, await t.count('[data-wd-dicts]'), asked.length], [+scene.split(' ').at(-1), 0, 0], scene + ': nothing before the answer, nor asked for');
    await wrong(t);
    t.eq([await t.count(AFTER + ' [data-wd-dicts]'), await t.texts(AFTER + THIS)], [1, line ? [line] : []], scene + ': after it, once, the card\'s line marked');
    const [bar, block, follows] = await t.see(() => { const a = document.querySelector('.dk-answerbar'), d = document.querySelector('[data-wd-dicts-after]'); return [a.getBoundingClientRect().bottom, d.getBoundingClientRect().top, !!(a.compareDocumentPosition(d) & 4)]; });
    t.eq([follows, form !== 'desk' || block >= bar], [true, true], scene + ': under the answer\'s buttons');
    if (await t.shown('#rating-bar [data-rating="again"]')) await t.press('#rating-bar [data-rating="again"]');
    if (await t.shown('#btn-next')) await t.press('#btn-next');
    t.eq(await t.count(AFTER), 0, scene + ': the next exercise starts without it');
  });
page('dicts: an older pack shows none', at('an older pack'), async t => {
  await wrong(t);
  t.eq([await t.count('[data-wd-dicts]'), await t.shown('#btn-next')], [0, true], 'an older pack: answered, there is nothing to show');
  t.eq(t.asked.filter(DOOR).length, 1, 'it was asked for once');
  await t.press(S + '[data-wd-sentence] .wd-w');
  t.eq([await t.count(CLOUD), await t.count(CLOUD + ' [data-wd-dicts]')], [1, 0], 'and a word opens as before');
});

/* in the cloud of the word */
for (const [scene, form] of [['cane 5', 'desk'], ['cane 5', 'mobile'], ['app/cane 5', 'phone'], ['app/cane 5', 'phone-sideways'], ['app/cane 5', 'tablet'], ['app/cane 5', 'tablet-sideways'], ['app/cane 5', 'split']])
  page('dicts: in the cloud, ' + form, at(scene, form), async t => {
    await t.press(ASKED);
    t.eq([await t.count(CLOUD + ' [data-wd-cloud-closed]'), await t.count(CLOUD + ' [data-wd-dicts]')], [1, 0], form + ': before the answer the word asked is closed');
    await t.key('Escape');
    await wrong(t);
    t.eq([await t.texts(AFTER + THIS), await t.see(() => { const d = document.querySelector('[data-wd-dicts-after] [data-wd-dicts-more]'); return [d.open, d.querySelector('summary').textContent]; })], [['dog'], [false, '2 more entries']], form + ': under the exercise three entries stand and two are folded');
    if (form !== 'desk') t.eq(await t.see(() => { const r = document.querySelector('#btn-next').getBoundingClientRect(); return [getComputedStyle(document.querySelector('.dk-answerbar')).position, r.height > 0 && r.top >= 0 && r.bottom <= innerHeight]; }), ['fixed', true], form + ': and Next stays in reach');
    await t.press(ASKED);
    t.eq([await t.texts(CLOUD + THIS), await t.text(CLOUD + ' [data-wd-dicts-more] summary'), await t.count(CLOUD + ' [data-wd-entry]')], [['dog'], '4 more entries', 0], form + ': in the cloud the card\'s entry is open, the others folded, the meaning said once');
    const b = await t.box(CLOUD), h = await t.see(() => innerHeight);
    if (form !== 'phone-sideways') t.ok(b.h <= h * 0.75, form + ': and it stays a cloud, not a page', [b.h, h]);      // held sideways a phone is too low for three entries
  });

/* on the word's page, and in Add a word */
page('dicts: on the word\'s page', at('banca'), async t => {
  const taught = (await t.texts('[data-wd-dl="taught"]')).map(flat);
  t.eq([await t.text('.wd-dicts-page h2'), (await t.texts('h2')).includes('Senses')], ['In the dictionary', false], 'the entries, in place of the bare list of meanings');
  t.eq([taught.length, taught.every(x => /a unit of its own · \d+ sentences?$/.test(x))], [2, true], 'each meaning taught says so, and in how many sentences');
});
page('dicts: on the word\'s page, an older pack', at('dog, an older pack'), async t => {
  t.eq([await t.count('[data-wd-dicts]'), (await t.texts('h2')).filter(x => x === 'Senses').length], [0, 1], 'an older pack: the list of meanings, as before');
});
const DOOR = a => /\/words\/api\/entries/.test(a.path);
const find = async (t, w) => { await t.fill('[data-add-q]', w); await t.press('[data-add-look]'); };
const FOLD = '.wd-cand [data-wd-dicts-fold]', ADD = '[data-wd-add-here], [data-wd-add]';
page('dicts: in Add a word', at('the pair'), async t => {
  await t.press(ADD);
  await find(t, 'banca');
  t.eq([await t.count(FOLD), await t.see(s => document.querySelector(s).open, FOLD), await t.count(FOLD + ' [data-wd-dicts]')], [1, false, 0], 'a word found: its entries are folded');
  t.eq(t.asked.filter(DOOR).length, 0, 'and not asked for yet');
  await t.press(FOLD + ' summary');
  t.eq(await t.texts(FOLD + ' [data-wd-dl="taught"] .wd-dl-t'), ['bank (financial institution)', 'bench, seat'], 'one press opens them, both meanings marked');
  await find(t, 'pane');
  t.eq([await t.text('.wd-cand b'), await t.count(FOLD)], ['pane', 0], 'a word with no entries: no fold');
});
page('dicts: in Add a word, an older pack', at('the pair, an older pack'), async t => {
  await t.press(ADD);
  await find(t, 'dog');
  t.eq([await t.count('.wd-cand') > 0, await t.count(FOLD)], [true, 0], 'an older pack: no fold');
});

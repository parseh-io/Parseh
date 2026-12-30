// SPDX-License-Identifier: GPL-3.0-or-later
/* THE DICTIONARY DOOR (lib/dictdoor.py, lib/dictdoor.js; docs/dictionary.md): a word alone and with the sentence it was met in,
   what its cards and its page offer, a translation, a gloss, a review of the glosses, the dictionaries that are online only.
   What a search finds: fn/dictionary-door.py.  Scenes: scenes/dictionary-door.py. */
import { page } from '../stage.mjs';

const enc = encodeURIComponent;
const at = (code, q, s, i) => `/dictionary/${code}/?q=${enc(q)}` + (s == null ? '' : `&s=${enc(s)}&at=${i}`);
const D = src => `[data-dd-dict="${src}"]`;
const flat = s => String(s || '').replace(/\s+/g, ' ').trim();
/* the entries of a dictionary's part of the page, the marked ones with a star */
const hits = (t, src) => t.see(s => [...document.querySelectorAll(s + ' ul.dd-hits > li')].map(l => l.querySelector('.dd-head').textContent + (l.querySelector('[data-dd-in-sentence]') ? '*' : '')), D(src));
const parts = t => t.see(() => [...document.querySelectorAll('[data-dd-dict]')].map(d => d.getAttribute('data-dd-dict')));
const away = t => t.see(() => [...document.querySelectorAll('a[href], form[action]')].map(a => a.href || a.action).filter(h => /^http/.test(h) && !h.startsWith(location.origin)).map(decodeURIComponent));
const query = t => t.see(() => Object.fromEntries(new URLSearchParams(location.search)));
const NOSYN = [/\/mt\/synonyms\.en\.json$/];          // an optional download, not here
const SAID = '[data-dd-sentence-said]', BI = D('it.bilingual'), OWN = D('it.wiktionary');
const entry = async (t, code, q, src) => { await t.open(at(code, q)); await t.press(D(src) + ' a.dd-head'); };

for (const form of ['desk', 'mobile']) {
  page(`dictionary: a word met in a sentence, ${form}`, {scene: 'dictionary-door/words', form}, async t => {
    await t.open(at('it', 'parti'));
    const alone = await hits(t, 'it.bilingual');
    t.eq([[...alone].sort(), await t.count('[data-dd-sentence]')], [['parte', 'partire'], 0], `${form}: typed alone, both its words, none marked`);
    await t.open(at('it', 'parti', 'Domani tu parti presto.', 10));
    t.eq([await t.text('[data-dd-sentence] .dd-sent-text'), await t.texts('[data-dd-sentence] mark')], ['Domani tu parti presto.', ['parti']], `${form}: the sentence is shown, the word marked in it`);
    t.eq(await hits(t, 'it.bilingual'), ['partire*', 'parte'], `${form}: tu parti: partire first and marked, parte kept`);
    t.has(await t.text(SAID), 'The analyzer reads it in your sentence as partire, a verb: its entries come first, marked', `${form}: and it says so`);
    t.ok(await t.sideways() <= 0, `${form}: nothing is wider than the page`);
    await t.open(at('it', 'parti', 'Conosco le parti del libro.', 11));
    t.eq(await hits(t, 'it.bilingual'), ['parte*', 'partire'], `${form}: le parti: parte first`);
    await t.open(at('it', 'parti', 'Domani voi parti presto.', 11));
    t.has(await t.text(SAID), 'The analyzer reads it in your sentence as parte, a verb: no entry here has that reading', `${form}: a reading no entry has is said`);
    t.eq(await hits(t, 'it.bilingual'), alone, `${form}: and nothing is marked or moved for it`);
  });

  page(`dictionary: the sentence kept and left, ${form}`, {scene: 'dictionary-door/words', form}, async t => {
    await t.open(at('it', 'parti', 'Parti domani per Roma.', 0));
    t.eq(await t.texts('[data-dd-sentence] mark'), ['Parti'], `${form}: a word that begins its sentence is marked there`);
    await t.press(BI + ' a.dd-head');
    await t.press('[data-dd-back] a');
    t.eq([(await query(t)).s, await t.count('[data-dd-sentence]')], ['Parti domani per Roma.', 1], `${form}: an entry leads back to the search with its sentence`);
    await t.press('[data-dd-drop-sentence]');
    const q = await query(t);
    t.eq([q.q, q.s, q.at, await t.count('[data-dd-sentence], [data-dd-in-sentence]')], ['parti', undefined, undefined, 0], `${form}: "Without the sentence" leaves the word alone`);
    await t.open(at('it', 'parti', 'Una frase qualunque.', 2));
    t.eq([await t.count('[data-dd-sentence]'), (await hits(t, 'it.bilingual')).length], [0, 2], `${form}: a sentence without the word is left out`);
    await t.open(`/dictionary/it/?q=casa&s=${enc('Ich rufe dich morgen an.')}&pieces=4:4,21:2`);
    t.eq([await t.texts('[data-dd-sentence] mark'), await t.count('[data-dd-in-sentence]'), await hits(t, 'it.bilingual')], [['rufe', 'an'], 0, ['casa']], `${form}: a compound in two pieces: both marked, the word asked as it is`);
    await t.press(BI + ' a.dd-head');
    await t.press('[data-dd-back] a');
    t.eq([(await query(t)).pieces, await t.count('[data-dd-sentence] mark')], ['4:4,21:2', 2], `${form}: its pieces are there again after an entry`);
  });

  page(`dictionary: a sentence no analyzer reads, ${form}`, {scene: 'dictionary-door/words', form}, async t => {
    await t.open(at('fa', 'شیر', 'شیر را در لیوان ریختم.', 0));
    t.eq([await t.texts('[data-dd-sentence] mark'), await t.count('[data-dd-in-sentence]')], [['شیر'], 0], `${form}: it is shown, the word marked, no entry chosen by it`);
    t.has(await t.text(SAID), 'not used', `${form}: that it was not used is said`);
    t.eq(await t.see(() => getComputedStyle(document.querySelector('.dd-sent-text')).direction), 'rtl', `${form}: it reads from the right`);
    const out = await away(t);
    t.has(out.join(' '), 'شیر', `${form}: the online dictionaries are offered the word`);
    t.lacks(out.join(' '), /لیوان|ریختم|[?&]s=/, `${form}: and nothing else of the sentence`);
  });

  page(`dictionary: the cards of a search, ${form}`, {scene: 'dictionary-door/words', form}, async t => {
    await t.open(at('it', 'casa'));
    const own = OWN + ' ul.dd-hits > li', card = BI + ' ul.dd-hits > li';
    t.eq([await t.count(own + ' :is([data-dd-card-act="translate"], [data-dd-translate])'), await t.count(own + ' :is([data-dd-card-act="gloss"], [data-dd-gloss])')], [1, 1], `${form}: an entry in the word's language can be translated and glossed there`);
    t.eq(await t.texts(card + ' [data-dd-all]'), ['All 2 senses'], `${form}: a card that shows one of two senses says so`);
    t.has(await t.text(card + ' [data-dd-said]'), 'Written in English, the language you read', `${form}: an entry in the reader's own language says it is`);
    t.eq(await t.count(card + ' :is([data-dd-card-act], [data-dd-translate], [data-dd-gloss])'), 0, `${form}: and offers nothing on itself`);
    await t.press(own + ' :is([data-dd-card-act="translate"], [data-dd-translate])');
    t.has(await t.text(own + ' [data-dd-said]'), /No translator.*Reading help/, `${form}: with no translator here it says why, and where to get one`);
    t.eq([await t.count(own + ' [data-dd-translate]'), await t.count(own + ' [data-dd-gloss]')], [1, 1], `${form}: its buttons stay`);
    t.lacks(await t.text('main'), 'Written entries', `${form}: nothing of a written database where the language has none`);
    t.ok(await t.sideways() <= 0, `${form}: nothing is wider than the page`);
    const id = decodeURIComponent((await t.attr(OWN + ' a.dd-head', 'href')).split('/e/')[1].split('?')[0]), e = await t.get(`/dictionary/api/entry?lang=it&to=en&id=${enc(id)}`);
    await t.post('/dictionary/api/keep', {lang: 'it', id, to: 'en', kind: 'translation', items: [{hash: e.sentences[0].hash, text: 'KEPT ON ITS PAGE', by: {name: 'a test'}}]});
    await t.reload();
    t.has(await t.text(own + ' [data-dd-mt]'), 'KEPT ON ITS PAGE', `${form}: a translation kept for the entry is on its card`);
    await t.press(OWN + ' a.dd-head');
    t.has(await t.text('ol.dd-senses [data-dd-mt]'), 'KEPT ON ITS PAGE', `${form}: and on its page`);
  });

  page(`dictionary: the written database, ${form}`, {scene: 'dictionary-door/words', form}, async t => {
    await t.open(at('fa', 'دست'));
    const W = D('fa.written-en');
    t.eq((await parts(t)).filter(x => /bilingual|written/.test(x)), ['fa.bilingual', 'fa.written-en'], `${form}: it comes after the dictionary into English`);
    t.has(flat(await t.text(W)), /Written entries \(AI model\).*AI model \(Claude Sonnet\).*Not a published dictionary/, `${form}: it is named for what it is, with whose it is`);
    await t.press(W + ' a.dd-head');
    t.eq(await t.attr('ol.dd-senses .dd-def', 'lang'), 'en', `${form}: its entry has a page, explained in English`);
    t.has(await t.text('ol.dd-senses .dd-def'), 'hand', `${form}: with its meaning`);
    t.eq(await t.text('.dd-ex .dd-by'), '(a person’s translation, CoVoST 2)', `${form}: its example's translation is said to be a person's`);
    t.eq([await t.count('[data-dd-translate]'), await t.count('[data-dd-gloss]')], [1, 1], `${form}: what is Persian on it can be translated and glossed`);
  });

  page(`dictionary: many longer entries, ${form}`, {scene: 'dictionary-door/long', form, dark: form === 'mobile'}, async t => {
    await t.open(at('fa', 'دست'));
    const S = D('fa.wiktionary'), chips = `${S} .dd-chips`, seen = sel => t.see(s => [...document.querySelector(s).querySelectorAll('a')].filter(a => a.getClientRects().length).length, sel);
    t.has(await t.text('.dd-jump'), 'دهخدا', `${form}: the top line names the online dictionary with the others`);
    const few = await seen(chips);
    await t.press(S + ' [data-dd-chips-all]');
    t.eq([few > 0 && few <= 15, await seen(chips)], [true, 72], `${form}: 72 longer entries: the first few, all of them on a press`);
    t.eq((await t.texts(chips + ' a')).filter(x => x === 'دستار').length, 1, `${form}: a word with four entries is listed once`);
    t.lacks(await t.text('main'), 'NOTITLE', `${form}: no wiki markup in its definition`);
    await t.press(S + ' a.dd-head');
    t.lacks(await t.text('main'), 'NOTITLE', `${form}: nor on its page`);
    t.eq(await t.count('#dd-online [data-dd-online="dehkhoda"]'), 1, `${form}: its page has the online dictionary too`);
    await t.press('[data-dd-chips-all]');
    t.eq(await seen('.dd-chips'), 72, `${form}: and all 72`);
    t.ok(await t.sideways() <= 0, `${form}: nothing is wider than the page`);
  });

  page(`dictionary: no translator for a gloss, ${form}`, {scene: 'dictionary-door/long', form}, async t => {
    await entry(t, 'fa', 'دست', 'fa.wiktionary');
    await t.press('[data-dd-translate]');
    t.eq(await t.count('[data-dd-said] a[href$="#translators-fa-en"]'), 1, `${form}: Translate leads to the pair's translators`);
    await t.press('[data-dd-gloss]');
    t.has(await t.text('[data-dd-needs]'), 'word by word', `${form}: a gloss would be word by word, and it says so first`);
    t.has(await t.text('[data-dd-said]'), 'has not timed glossing Persian into English on this computer yet', `${form}: and that its time is not known`);
    await t.press('[data-dd-gloss-not]');
    t.eq([await t.see(() => document.querySelector('[data-dd-gloss]').disabled), flat(await t.text('[data-dd-said]')), t.wrote(/api\/gloss$/).length], [false, '', 0], `${form}: "Not now": nothing begins, the button is back`);
    await t.press('[data-dd-gloss]');
    await t.press('[data-dd-said] [data-dd-pair-needs]');
    t.eq(await t.count('[data-gl-pair="fa-en"] [data-gl-all]'), 1, `${form}: the way it gives opens the pair's card, with its button`);
    await t.open('/settings/reading-help/');
    await t.choose('[data-gl-see]', 'tr-en');
    t.eq(await t.count('[data-gl-pair="tr-en"]'), 1, `${form}: where no pair was asked for, one can be chosen`);
  });

  page(`dictionary: online dictionaries at the door, ${form}`, {scene: 'dictionary-door/long', form, open: true}, async t => {
    const L = c => `[data-dd-lang="${c}"]`;
    t.has(flat(await t.text(L('fa'))), /دهخدا.*\(online\)/, `${form}: Persian's is named beside the ones that are here`);
    t.eq(await t.count(L('fr') + ' input[name="q"]'), 1, `${form}: French has none here and one online: it can be searched`);
    t.has(await t.attr(L('fr') + ' a.dd-primary', 'href'), /#lang-fr$/, `${form}: "Get a dictionary in French" leads to French's own card`);
    t.all(await t.see(() => [...document.querySelectorAll('.dd-src')].filter(e => /not here/.test(e.textContent)).map(e => (e.querySelector('a[data-dd-get-src]') || {getAttribute: () => ''}).getAttribute('href'))),
          h => /\/settings\/reading-help\/#lang-[a-z]+$/.test(h), `${form}: each that is not here leads to its language's card`);
    await t.open(at('fr', 'mot'));
    t.eq((flat(await t.text('main')).match(/No dictionary in French is here yet/g) || []).length, 1, `${form}: that nothing is installed is said once`);
    await t.post('/dictionary/api/online-switch', {on: false});
    await t.open('/dictionary/');
    t.eq([await t.count(L('fr')), await t.count('[data-dd-online-src]'), await t.count(L('fr') + ' input')], [1, 0, 0], `${form}: switched off, none is named, and no box that could find nothing`);
  });
}

page('dictionary: the text\'s own variety', {scene: 'dictionary-door/words'}, async t => {
  await t.open(at('ar', 'بيت'));
  const plain = await parts(t);
  t.eq(plain[0], 'ar.bilingual', 'alone, Arabic comes first');
  await t.open(at('ar', 'بيت') + '&variety=egy');
  const egy = await parts(t);
  t.eq([egy[0], [...egy].sort()], ['ar.bilingual-egy', [...plain].sort()], 'from an Egyptian text, the Egyptian comes first and none is hidden');
  await t.press(D('ar.bilingual-egy') + ' a.dd-head');
  t.eq((await query(t)).variety, 'egy', 'and its entry still knows it');
});

page('dictionary: in a sheet of the app', {scene: 'dictionary-door/words', form: 'mobile'}, async t => {
  const framed = () => t.see(() => document.documentElement.hasAttribute('data-dd-framed'));
  const s = at('it', 'parti', 'Domani tu parti presto.', 10);
  await t.open(s);
  t.eq(await framed(), false, 'on its own it keeps its bar');
  await t.open(s + '&frame=sheet');
  t.eq(await framed(), true, 'in the sheet it draws no bar of its own');
  await t.press(BI + ' a.dd-head');
  t.eq([(await query(t)).frame, await framed()], ['sheet', true], 'nor on an entry reached from it');
  await t.press('[data-dd-back] a');
  t.eq([(await query(t)).frame, await framed()], ['sheet', true], 'nor on the way back');
  t.eq(await t.see(() => window.ParsehBridge.app()), null, 'on its own, a page of the door has no app');
  await t.open('/dictionary/');
  await t.see(src => { window.ParsehApp = {mark: 'the parent’s'}; const f = document.createElement('iframe'); f.id = 'sheet'; f.src = src; document.body.appendChild(f); return new Promise(go => { f.onload = () => go(true); }); }, s + '&frame=sheet');
  await t.settle();
  t.eq(await t.see(() => { const w = document.getElementById('sheet').contentWindow; return [typeof w.ParsehApp, (w.ParsehBridge.app() || {}).mark]; }), ['undefined', 'the parent’s'], 'in a frame it finds the app of the page around it');
});

page('dictionary: the Parseh link extension', {scene: 'dictionary-door/words'}, async t => {
  const NEED = '[data-dd-need]', UPDATE = '[data-dd-ext-update]', shipped = (await t.get('/dictionary/api/online?lang=fa&q=x')).link_xpi;
  const hello = async (version, dict) => { await t.open(at('fa', 'شیر')); await t.see(m => postMessage(m, location.origin), {from: 'parseh-link', kind: 'hello', v: 1, version, access: true, dict}); await t.settle(); };
  const reads = access => ({v: 1, sites: ['dehkhoda'], access});
  await t.open(at('fa', 'شیر'));
  t.eq([await t.count('[data-dd-install]'), /for Firefox/.test(await t.text(NEED)), await t.attr(NEED + ' [data-dd-guide]', 'href')].map(x => /^\/guide\/site\//.test(x) ? 'the guide' : x), [0, true, 'the guide'], 'in another browser: it is for Firefox, with the way to its page in the guide');
  await hello(shipped.version, reads(false));
  t.has(flat(await t.text(NEED)), /^Firefox does not let the Parseh link extension read .+: allow it on Firefox’s Add-ons page \(about:addons\) → Parseh link → Permissions\.$/, 'a site Firefox does not grant it: said, with where to allow it');
  await hello(shipped.version, reads(true));
  t.eq([await t.count(UPDATE), await t.count(NEED)], [0, 0], 'the one Parseh ships: nothing to say');
  await hello('0.8.7', reads(true));
  t.eq([(await t.texts(UPDATE)).map(x => x.includes(`Update the extension (${shipped.version})`)), await t.count(NEED)], [[true], 0], 'an older one: a line offers the new one');
  await hello('0.8.3', null);
  t.eq([await t.count(UPDATE), (await t.text(NEED)).includes(`Update the extension (${shipped.version})`)], [0, true], 'one too old to read a dictionary: the new one is needed');
  await t.page.addInitScript(() => Object.defineProperty(navigator, 'userAgent', {get: () => 'Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0'}));
  await t.open(at('fa', 'شیر'));
  t.eq(await t.attr(NEED + ' [data-dd-install]', 'href'), shipped.url, 'in Firefox without it: it can be installed from here');
  t.has(await t.text(NEED), 'then reload this page', 'and what to do after is said');
});

for (const [to, name] of [['en', 'English'], ['it', 'Italian']])
  page(`dictionary: a translation for a reader of ${name}`, {scene: 'dictionary-door/translated', refusals: NOSYN, storage: {parseh_dict_to_fa: to}}, async t => {
    const ask = async () => t.later('what the translator was asked'), wants = [['fa', to, ['خسته شدم.']]];
    await entry(t, 'fa', 'شدن', 'fa.bilingual');
    t.eq(await t.see(() => [...document.querySelectorAll('.dd-def .dd-w')].find(w => /become/.test(w.textContent)).getAttribute('data-l')), 'en', `${name}: a word of an English definition leads to the English dictionary`);
    t.eq(flat(await t.text('[data-dd-said]')), '1 passage', `${name}: one passage is in Persian`);
    await t.press('[data-dd-translate]');
    t.eq(await ask(), wants, `${name}: it alone is translated, from Persian, once`);
    t.has(await t.text('ol.dd-senses'), 'T:خسته شدم.', `${name}: and drawn`);
    t.lacks(await t.text('ol.dd-senses'), 'T:to become', `${name}: the English definitions are left as they are`);
    await t.open(at('fa', 'شدن'));
    t.has(await t.text(D('fa.bilingual')), 'Translated', `${name}: its card says it is translated`);
    await t.open(at('fa', 'ساختن'));
    const english = async () => [flat(await t.text('[data-dd-said]')), await t.count(':is([data-dd-card-act], [data-dd-translate], [data-dd-gloss], [data-pc])')];
    const note = to === 'en' ? /^Written in English, the language you read/ : /^Written in English: Translate and Gloss with Parseh are for what is written in Persian\.$/;
    let [said, n] = await english();
    t.eq([note.test(said), n], [true, 0], `${name}: a card with English alone says so and offers nothing`);
    await t.press(D('fa.bilingual') + ' a.dd-head');
    [said, n] = await english();
    t.eq([note.test(said), n], [true, 0], `${name}: nor does its page`);
  });

page('dictionary: what an older Parseh translated and glossed of the English', {scene: 'dictionary-door/glossed before', refusals: NOSYN, storage: {parseh_dict_to_fa: 'it'}}, async t => {
  await t.open(at('fa', 'شدن'));
  await t.press(D('fa.bilingual') + ' :is([data-dd-card-act="translate"], [data-dd-translate])');
  t.eq(await t.later('what the translator was asked'), [['fa', 'it', ['خسته شدم.']]], 'on a card, the Persian example alone is asked');
  t.eq(await t.text(D('fa.bilingual') + ' [data-dd-translate]'), 'Translated', 'and the card is then done');
  const id = decodeURIComponent((await t.attr(D('fa.bilingual') + ' a.dd-head', 'href')).split('/e/')[1].split('?')[0]), e = await t.get(`/dictionary/api/entry?lang=fa&to=it&id=${enc(id)}`);
  t.eq((({sentences, left}) => ({sentences, left}))(await t.get(`/dictionary/api/gloss-estimate?lang=fa&to=it&id=${enc(id)}`)), {sentences: 1, left: 0}, 'a gloss would be of one sentence');
  await t.post('/dictionary/api/keep', {lang: 'fa', id, to: 'it', kind: 'translation', items: [{hash: e.sentences.find(s => s.key === 's0').hash, text: 'KEPT FROM BEFORE', by: {name: 'a test'}}]});
  await t.press(D('fa.bilingual') + ' a.dd-head');
  t.has(await t.text('ol.dd-senses'), 'KEPT FROM BEFORE', 'what was kept of a definition is still shown');
  t.has(await t.text('ol.dd-senses .dd-gl'), 'GLOSSED BEFORE', 'and so is a gloss of it');
  t.eq(await t.count('[data-dd-again-gloss], [data-dd-pair-needs]'), 0, 'with nothing offered on it');
});

page('dictionary: two glosses made the same way', {scene: 'dictionary-door/glossed'}, async t => {
  await entry(t, 'fa', 'دست', 'fa.wiktionary');
  t.eq([await t.count('.dd-gl'), await t.count('[data-dd-made]')], [2, 1], 'how they were made is said once');
  t.eq(await t.see(() => getComputedStyle(document.querySelector('[data-dd-made]')).direction), 'ltr', 'and reads from the left');
});

page('dictionary: a gloss sent to a paired computer', {scene: 'dictionary-door/sent', form: 'phone'}, async t => {
  await entry(t, 'fa', 'دست', 'fa.wiktionary');
  await t.press('[data-dd-gloss]');
  if (await t.count('[data-dd-gloss-start]')) await t.press('[data-dd-gloss-start]');
  t.has(flat(await t.text('[data-dd-said]')), /^Waiting for a computer: 2 passages to gloss\./, 'the page says where it is');
  t.ok(await t.see(() => document.querySelector('[data-dd-gloss]').disabled), 'and it is not sent twice');
});

page('dictionary: a gloss made here, and its review offered', {scene: 'dictionary-door/words'}, async t => {
  await entry(t, 'it', 'casa', 'it.wiktionary');
  t.eq(await t.count('[data-dd-review]'), 0, 'with no gloss there is nothing to review');
  await t.press('[data-dd-gloss]');
  await t.press('[data-dd-gloss-start]');
  await t.move(8000);
  t.eq(await t.count('ol.dd-senses .dd-gl'), 2, 'both its texts are glossed');
  t.eq(await t.count('[data-dd-review]'), 1, 'and their review is offered at once');
});

page('dictionary: the glosses reviewed by an AI assistant', {scene: 'dictionary-door/reviewed', refusals: NOSYN}, async t => {
  await entry(t, 'it', 'casa', 'it.wiktionary');
  const senses = () => t.text('ol.dd-senses'), button = async words => { await t.see(w => { document.querySelectorAll('[data-named]').forEach(b => b.removeAttribute('data-named')); [...document.querySelectorAll('button')].find(b => b.textContent.trim() === w && b.getClientRects().length).setAttribute('data-named', ''); }, words); await t.press('[data-named]'); };
  t.eq(await t.see(() => [...document.querySelectorAll('.dd-doubt')].map(e => e.querySelector('.dd-fa').textContent)), ['destinato ad abitazione.'], 'the chunk Parseh was not sure of is marked, and no other');
  t.has(await t.attr('.dd-doubt', 'title'), 'name none of its words', 'with the reason');
  await t.press('.dd-doubt');
  t.has(await t.text('.dd-doubt-say'), /not sure of this one: .*name none of its words\.$/, 'a press writes it out');
  await t.key('Enter');
  t.eq(await t.count('.dd-doubt-say'), 0, 'the next puts it away');
  t.eq(await t.text('[data-dd-review]'), 'Have an AI assistant review the glosses…', 'the review is offered');
  await t.press('[data-dd-review]');
  t.has(flat(await t.text('.pr-box')), /unsure of 1 of the 4 glosses here: the ones marked\..*Only what Parseh doubted.*1 passage, about.*Also what looks odd.*Everything.*4 passages/, 'it counts what the page marks, and says what each choice would send');
  await t.resize(390, 844);
  t.all(await t.see(() => ['pr-kshare', 'pr-kcount'].map(id => { const c = e => { const r = e.getBoundingClientRect(); return r.top + r.height / 2; }; return Math.abs(c(document.getElementById(id)) - c(document.querySelector(`label[for=${id}]`))); })), px => px < 12, 'at a phone\'s width each choice\'s button stands on the line of its words');
  await t.resize(1280, 800);
  await button('Prepare the folder');
  const {first, skill} = await t.later('the review\'s folder');
  t.eq([first.fa, skill], ['destinato ad abitazione.', true], 'the folder holds the doubtful passage and how to answer');
  await t.later('an assistant answers');
  await button('Take the answers in');
  t.has((await t.texts('.pr-said')).join(' '), /Taken in.*1 changed/, 'the answer is taken in');
  await button('Close');
  t.has(await senses(), 'meant to be lived in', 'and is on the page');
  await t.press('[data-dd-review]');
  await button('Take back');
  await button('Close');
  t.has(await senses(), 'for a dwelling', 'taken back, the gloss is as it was');
  t.lacks(await senses(), 'meant to be lived in', 'and the answer is gone');
});

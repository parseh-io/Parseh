// SPDX-License-Identifier: GPL-3.0-or-later
/* CHOOSING A PAIR, AND ITS TOPICS (lib/words.js): never a language with itself, a refused address with its reason and a way on, the topics' order and the
   search in their list. */
import { page } from '../stage.mjs';

const at = (scene, form = 'desk', more) => ({scene: 'words-pair/' + scene, form, open: true, ...more});
const LANG = '[data-ch-lang]', GLOSS = '[data-ch-gloss]', GO = '[data-ch-go]', path = t => t.see(() => location.pathname + location.search);
const value = (t, s) => t.see(s => document.querySelector(s).value, s), options = (t, s) => t.see(s => [...document.querySelectorAll(s + ' option')].map(o => o.value), s);
const both = async t => [await value(t, LANG), await value(t, GLOSS)];
const FORMS = [['desk', ''], ['phone', 'app/']];

for (const [form, a] of FORMS)
  page('pair: the chooser, ' + form, at(a + 'door', form), async t => {
    t.eq((await t.see(() => [...document.querySelectorAll('a[href^="/words/"]')].map(a => a.getAttribute('href')))).filter(h => /\/words\/([a-z]{2,3})(\.[a-z0-9]+)?-\1\/|xx-/.test(h)), [], form + ': no link to a language with itself, nor to one that is gone');
    t.eq(await t.attr('a[data-pick="en"]', 'href'), '/words/en-it/', form + ': English opens with its meanings in Italian');
    t.eq([await t.text('[data-wd-chooser] .wd-h2'), await t.texts('.wd-ch-row > span')], ['Choose the pair', ['The language I learn', 'The language the meanings are shown in']], form + ': the door opens on the choice, each side named');
    const learned = await options(t, LANG), wrong = [];
    t.eq(learned.length, 12, form + ': every language can be learned');
    for (const L of learned) {
      await t.choose(LANG, L);
      const [g, last] = await t.see(async ([G, GO]) => { const s = document.querySelector(G), all = [...s.options].map(o => o.value), bad = []; for (const g of all) { s.value = g; s.dispatchEvent(new Event('change', {bubbles: true})); bad.push([g, document.querySelector(GO).getAttribute('href')]); } return [all, bad]; }, [GLOSS, GO]);
      if (g.includes(L)) wrong.push(L + ' with itself');
      for (const [x, h] of last) if (h !== `/words/${L}-${x}/`) wrong.push(`${L} with ${x} opens ${h}`);
    }
    t.eq(wrong, [], form + ': with every other language for its meanings, never itself');
    await t.choose(LANG, 'fa'); await t.choose(GLOSS, 'it'); await t.choose(LANG, 'it');
    t.eq(await both(t), ['it', 'fa'], form + ': the language of the meanings chosen to be learned: the two change places');
    t.eq(await t.see(s => [...document.querySelector(s).options].find(o => o.value === 'en').textContent, GLOSS), 'English — a pack is here', form + ': each language says what is here for it');
    if (!a) { await t.see(s => document.querySelector(s).focus(), LANG); await t.key('ArrowDown'); await t.key('ArrowDown'); }
    t.eq(await path(t), '/words/?all', form + ': nothing opens until Open is pressed');
  });
for (const [name, address, why] of [['en-en', 'en-en/', 'English cannot be learned with its meanings shown in English'], ['en-en/study', 'en-en/study', 'English cannot be learned'], ['xx-en', 'xx-en/', 'no language with the code “xx”']])
  page('pair: refused, ' + address, at(name, 'desk', {refusals: [/\/words\/(en|xx)-en/]}), async t => {
    const kept = await t.later('en-en');
    await t.move(2000);
    t.eq([await path(t), (await t.text('[data-wd-why]')).includes(why), await t.shown(GO)], ['/words/' + address, true, true], address + ' stays, says why, and offers a pair to open');
    if (name !== 'en-en') return;
    t.eq([await value(t, LANG), (await options(t, GLOSS)).includes('en')], ['en', false], 'the choice starts from English, and does not offer English again');
    await t.press(GO);
    t.eq([await path(t), (await t.text('[data-ch-pair]')).trim(), await t.see(() => localStorage.getItem('parseh_lang'))], ['/words/en-it/', 'English, its meanings shown in Italian', 'en'], 'and leads to the pair chosen, which is remembered');
    t.eq([await t.later('en-en'), kept[0]], [kept, ['pair.json', 'schedule']], 'what an older Parseh left of the pair is as it was');
    await t.open('/words/');
    t.eq(await path(t), '/words/en-it/', 'the door opens on it from now on');
  });
page('pair: its state cannot be read', at('state fails', 'desk', {refusals: [/\/words\/api\/state/, /status of [45]/]}), async t => {
  t.eq([await t.text('[data-wd-chooser] [data-wd-why]'), await t.shown(GO)], ['the state could not be read', true], 'the reason, and another pair to open');
});
page('pair: another one, from its page', at('German', 'mobile'), async t => {
  await t.press('[data-wd-chooser] summary');
  t.eq(await t.shown('[data-ch-go-row]'), false, 'nothing to open while the pair is the one shown');
  await t.choose(GLOSS, 'it');
  t.eq([await t.attr(GO, 'href'), await t.shown(GO), await t.sideways()], ['/words/de-it/', true, 0], 'another one chosen, the button opens it');
});

/* ---------------- the topics */
const ORDER = ['food', 'family', 'animal', 'motion (verbs)', 'Cien años de soledad', 'astronomy', 'heraldry', 'Islam', 'war'];
const HEAD = '[data-wd-tp-toggle]', FIND = '[data-wd-tp-find]', SAYS = '[data-wd-choice-line] [data-wd-choice-said]', TOPIC = x => `[data-wd-what] .wd-wt-row[data-topic="${x}"] .wd-wt-topic`;
const left = t => t.see(() => [...document.querySelectorAll('[data-wd-topics-card] li[data-topic]:not([hidden]) .wd-rname')].map(e => e.textContent));
for (const [form, a] of FORMS) {
  page('pair: its topics in order, ' + form, at(a + 'topics', form), async t => {
    t.eq(await t.texts('[data-wd-topics-card] li[data-topic] .wd-rname'), ORDER, form + ': the everyday ones, a book by its title, the rest, the sensitive ones last');
    await t.press('[data-wd-choice-line] [data-wd-choose]');
    t.eq(await t.texts('[data-wd-what] .wd-wt-row[data-topic] .wd-wt-name'), ['Every topic', ...ORDER], form + ': the same order in What to study, every topic first');
    await t.press(TOPIC('Islam'));
    await t.press('[data-wd-ch-go]');
    t.has(await t.text(SAYS), /^Studying: Islam, every level/, form + ': one chosen, the Study card says so');
    const r = await t.post('/words/api/next', {code: 'es', gloss: 'en', filter: {topic: 'Islam'}});
    t.eq([r.state, /^islam/.test(r.unit)], ['ok', true], form + ': and its words are asked');
    await t.press('[data-wd-choice-line] [data-wd-choose]');
    await t.press(TOPIC(''));
    await t.press('[data-wd-ch-go]');
    t.has(await t.text(SAYS), /^Studying: Every topic, every level/, form + ': every topic again');
  });
  page('pair: looking for a topic, ' + form, at(a + 'topics', form), async t => {
    t.eq([await t.shown('[data-wd-tp-panel]'), (await t.text(HEAD)).trim(), await t.attr(HEAD, 'aria-expanded')], [false, 'Topics · 9', 'false'], form + ': the list is folded, and says how many there are');
    if (a) t.ok((await t.box(HEAD)).h >= 44, form + ': its heading is as high as a finger', await t.box(HEAD));
    if (a) { await t.press(HEAD); await t.press(FIND); }
    else {
      await t.see(s => document.querySelector(s).focus(), HEAD);
      await t.key('Enter');
      await t.key('Tab');
    }
    t.eq([await t.shown(FIND), await t.see(() => document.activeElement.hasAttribute('data-wd-tp-find')), await t.see(() => getComputedStyle(document.querySelector('.wd-tp-list')).overflowY)], [true, true, 'auto'], form + ': open, the search is at hand, and a long list scrolls by itself');
    await t.type(null, 'isl');
    t.eq(await left(t), ['Islam'], form + ': three letters leave what has them');
    await t.fill(FIND, 'CIEN ANOS');
    t.eq(await left(t), ['Cien años de soledad'], form + ': a book is found by its title, with no accents');
    await t.fill(FIND, 'zzz');
    t.eq([await left(t), await t.text('[data-wd-tp-none]')], [[], 'No topic matches “zzz”.'], form + ': nothing found, said');
    await t.key('Escape');
    t.eq([(await left(t)).length, await t.sideways()], [9, 0], form + ': Escape brings them all back');
    await t.reload();
    t.eq(await t.shown(FIND), true, form + ': left open, it is open again on this device');
    await t.see(() => localStorage.clear());
    await t.reload();
    t.eq(await t.shown('[data-wd-tp-panel]'), false, form + ': and folded on another device, which kept nothing');
  });
}

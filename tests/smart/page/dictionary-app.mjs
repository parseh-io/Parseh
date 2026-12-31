// SPDX-License-Identifier: GPL-3.0-or-later
/* THE DICTIONARY ON A DEVICE, in the app (lib/dictdoor.py, lib/appsettings.js): the door and an entry under the app's own bar,
   what is sent to a computer, an entry the app itself reads online, and the way to each dictionary that is not here.  What
   really comes back from a computer is journey/dictionary-away.mjs. */
import { page } from '../stage.mjs';

const flat = s => (s || '').replace(/\s+/g, ' ').trim();
const app = (name, scene, fn, o = {}) => page('dictionary, the app: ' + name, {scene: 'dictionary-app/' + scene, form: 'phone', ...o}, fn);
const main = async t => flat(await t.see(() => document.querySelector('main').innerText));
/* a language's card of the device's Reading help: open, in the upper half of the screen */
const landed = (t, code) => t.see(c => { const e = document.querySelector(`[data-lang-card="${c}"]`), r = e && e.getBoundingClientRect(); return [location.pathname, !!e && e.open, !!r && r.top >= 0 && r.top < innerHeight / 2]; }, code);
const HERE = ['/m/settings/reading/', true, true];

app('the door, a search, an entry', 'paired', async t => {
  await t.open('/');
  await t.press('a.m-door[href="/dictionary/"]');
  const it = flat(await t.text('[data-dd-lang="it"]'));
  t.has(it, 'Italian Wiktionary', 'the app\'s first page leads to it: a dictionary here is named'); t.has(it, 'CC BY-SA 4.0', 'with its licence');
  t.ok(await t.shown('.dk-bar') && await t.see(() => document.documentElement.classList.contains('ab-dictionary')), 'under the app\'s own bar');
  await t.type('[data-dd-lang="it"] input[name="q"]', 'case');
  await t.press('[data-dd-lang="it"] button[type="submit"]');
  t.has(flat(await t.text('.dd-hits li')), /casa.*case is a form of casa/, 'a form is found under its word');
  const heads = async where => {
    const g = await t.see(() => { const b = document.querySelector('.dk-bar'), m = document.querySelector('main.dd-main'), h = m.querySelector('h1.idx'), first = [...m.children].find(e => e.getBoundingClientRect().height > 0);
      return {bar: b.innerText.replace(/\s+/g, ' '), h1: !!h && h.getBoundingClientRect().height > 0, gap: Math.round(first.getBoundingClientRect().top - b.getBoundingClientRect().bottom)}; });
    t.has(g.bar, 'Dictionary · Italian', where + ': the bar names the language'); t.ok(!g.h1 && g.gap <= 24, where + ': with no second title, and no blank band under it', g);
  };
  t.eq(await t.small('main'), [], 'what it finds: every tap area is a finger\'s size, a dictionary\'s own heading too');
  await heads('the search');
  await t.press('.dd-hits a.dd-head');
  await heads('an entry');
  const said = await main(t);
  t.has(said, 'Edificio destinato ad abitazione', 'the entry: its definition'); t.has(said, 'Torno a casa', 'and its example'); t.has(said, '2 passages', 'and how many of them could be translated');

  await t.press('[data-dd-translate]');
  t.eq(await t.texts('[data-dd-send] [data-pc]'), ['Send to Study computer'], 'no translator here: Translate offers to send it to the computer');
  await t.press('[data-dd-gloss]');
  const offer = flat(await t.text('.pj-panel'));
  t.has(offer, 'Parseh glosses on a computer', 'Gloss with Parseh: a device glosses nothing itself'); t.has(offer, 'No paired computer that can do it is known', 'and it says that none can');
  await t.see(() => { [...document.querySelectorAll('.pj-panel button')].find(b => b.textContent.trim() === 'Close').click(); }); await t.settle();
  t.has(await t.text('[data-dd-said]'), 'glosses on a computer', 'closed, the page says why');
  t.eq(await t.see(() => document.querySelector('[data-dd-gloss]').disabled), false, 'and it can be asked again');
}, {refusals: [/dictionary\/api\/gloss$/]});
app('a word explained in another language', 'paired', async t => {
  await t.open('/dictionary/fa/?q=' + encodeURIComponent('ساختن'));
  await t.press('.dd-hits a.dd-head[href*="bilingual"]');
  t.eq(flat(await t.text('[data-dd-said]')), 'Written in English: Translate and Gloss with Parseh are for what is written in Persian.', 'read in Italian: a definition in English says why there is nothing to press');
  t.eq(await t.count('[data-dd-translate], [data-dd-gloss], [data-dd-send]'), 0, 'and there is nothing');
}, {storage: {parseh_dict_to_fa: 'it'}});
app('an online entry the app read', 'alone', async t => {
  await t.page.addInitScript(() => { document.addEventListener('DOMContentLoaded', () => { window.ParsehBridge = Object.assign({}, window.ParsehBridge, {app: () => ({onlineDictionary: {lookUp: () => Promise.resolve(window.__capture)}})}); }); });
  await t.page.addInitScript(c => { window.__capture = c; }, t.notes.capture);
  await t.open('/dictionary/fa/?q=' + encodeURIComponent(t.notes.word));
  await t.press('[data-dd-online="dehkhoda"] [data-dd-ask]');
  const how = flat(await t.text('[data-dd-online="dehkhoda"]'));
  t.has(how, /read in the app \d{4}-/, 'its card says that the app read it, and when'); t.lacks(how, 'your browser', 'and not the browser');
  await t.press('[data-dd-online="dehkhoda"] .dd-hits a.dd-head');
  t.has(await main(t), /read in the app \d{4}-/, 'and so does its page');
});

app('the dictionaries of the device', 'alone', async t => {
  await t.open('/m/settings/reading/');
  await t.see(() => ['it', 'tr'].forEach(c => { for (let e = document.querySelector(`[data-lang-card="${c}"]`); e; e = e.parentElement) if (e.tagName === 'DETAILS') e.open = true; })); await t.settle();
  const row = c => t.text(`[data-lang-card="${c}"] [data-item="own:${c}.wiktionary"]`).then(flat), it = await row('it'), tr = await row('tr');
  t.has(it, 'In Italian · Italian Wiktionary (CC BY-SA 4.0)', 'one that is here'); t.has(it, /✓.*Remove/, 'is said to be, and can be removed');
  t.has(tr, /49 MB.*Get/, 'one that is not: what its download weighs');
  await t.press('[data-lang-card="tr"] [data-item="own:tr.wiktionary"] [data-get]');
  const sheet = flat(await t.see(() => document.body.innerText));
  t.has(sheet, '49 MB will be downloaded', 'asked for: it says so before anything is downloaded'); t.has(sheet, /free/i, 'with the room there is');
  await t.see(() => { [...document.querySelectorAll('button')].filter(b => b.getClientRects().length).find(b => b.textContent.trim() === 'Cancel').click(); }); await t.settle();
  t.lacks(flat(await t.see(() => document.body.innerText)), 'will be downloaded', 'Cancel puts that away');
  t.eq([/Get/.test(await row('tr')), /Remove/.test(await row('tr'))], [true, false], 'and nothing was downloaded');
});
app('where its links lead', 'alone', async t => {
  await t.open('/dictionary/');
  await t.press('[data-dd-lang="fr"] a.dd-primary');
  t.eq(await landed(t, 'fr'), HERE, '"Get a dictionary in French": French\'s own card, open');
  for (const [from, code] of [['/dictionary/', 'tr'], ['/dictionary/fr/', 'fr']]) {
    await t.open(from);
    t.has(await t.text(`a[data-dd-get-src="${code}.wiktionary"]`), /\d MB to download/, `${from}: the size of one that is not here`);
    await t.press(`a[data-dd-get-src="${code}.wiktionary"]`);
    t.eq(await landed(t, code), HERE, `${from}: is a way to its language's card`);
  }
  await t.open('/dictionary/'); await t.open('/m/settings/reading/#glossing-it-en');
  t.eq(await t.count('[data-gl-pair="it-en"] a[data-gl-devices]'), 1, 'a pair no computer glosses: its card is there with nothing on the shelf, and names Devices');
  await t.press('[data-gl-pair="it-en"] a[data-gl-devices]');
  t.eq([await t.see(() => location.pathname), await t.shown('main, .as-page')], ['/m/settings/devices/', true], 'which it opens');
});
for (const [scene, why, says, to] of [['alone', 'pair', /./, '/m/settings/devices/'], ['paired', 'lacks', /Study computer.*no sentences people translated for this pair: get them there/, undefined]])
  app(`the count of meanings nobody here can make, ${scene}`, scene, async t => {
    await t.open('/m/settings/reading/');
    const n = await t.see(() => { const e = document.querySelector('[data-gc="it-en"] [data-gc-nobody]'), a = e && e.querySelector('a'); return e && {why: e.getAttribute('data-gc-nobody'), says: e.textContent, to: a && a.getAttribute('href')}; });
    t.eq(n && n.why, why, 'its row says why'); t.has(n && n.says, says, 'and what to do'); if (to) t.eq(n && n.to, to, 'with the way there');
  });

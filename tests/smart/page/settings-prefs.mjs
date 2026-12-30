// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT FOLLOWS A PERSON, ON THE PAGE (lib/prefs.js): what the server brings is put on and announced, what the page writes is
   sent, and only what the server would keep.  The server's side: fn/settings-prefs.py. */
import { page } from '../stage.mjs';

const BOOK = '/books/persian/mini-fa/reader/';
const wide = '\u{1D4D0}', MANY = 'x'.repeat(13);
const hear = t => t.page.addInitScript(() => { window.__heard = []; document.addEventListener('parseh:pref', e => window.__heard.push([e.detail.key, e.detail.value])); });
const heard = t => t.see(() => window.__heard.splice(0)), kept = (t, keys) => t.see(keys => keys.map(k => localStorage.getItem(k)), keys);
/* what the page has sent since the last time this was asked */
const sent = async t => { await t.move(5000); const out = {}; for (const a of t.wrote(/__prefs/).slice(t.from || 0)) for (const [k, v] of Object.entries((typeof a.body === 'string' ? JSON.parse(a.body) : a.body || {}).settings || {})) if (/^bk_/.test(k)) out[k] = v.v; t.from = t.wrote(/__prefs/).length; return out; };

page('what the server brings', {scene: 'settings/prefs', form: 'desk', storage: {'bk_lvl:de:vocal': 'Mein', bk_cont: '1'}, refusals: [/timings\.json/]}, async t => {
  await hear(t); await t.open(t.notes.reader); await t.move(2000);
  t.eq(await kept(t, ['bk_lvl:fa:vocal', 'bk_cont', 'bk_rate', 'bk_lvl:de:vocal']), ['Mine', '0', '1.5', 'Mein'], 'a level’s name, "keep going" and the speed are this device’s too, and its own name for another language stays');
  t.eq(await kept(t, ['bk_lvl:fa:chunks', 'bk_lvl:../x', 'evil', 'bk_no1']), [null, null, null, null], 'a name too long, a key that is none and what is shown on another device are not taken');
  t.eq(await t.see(() => document.getElementById('cont').classList.contains('on')), false, 'the page wears it: "keep going" is off');
  t.eq((await heard(t)).filter(e => /^bk_(lvl|cont|rate)/.test(e[0])).sort(), [['bk_cont', '0'], ['bk_lvl:fa:vocal', 'Mine'], ['bk_rate', '1.5']], 'and each is announced to the page once');
  t.eq((await sent(t))['bk_lvl:de:vocal'], 'Mein', 'the name the server has not is sent to it');
});
page('what the page says already', {scene: 'settings/prefs', form: 'desk', storage: {bk_cont: '0', ['bk_pos:' + BOOK]: JSON.stringify({i: 4})}, refusals: [/timings\.json/]}, async t => {
  await t.open(t.notes.reader); await t.move(2000);
  t.eq(await t.see(() => document.getElementById('cont').classList.contains('on')), false, 'off here and off at the server: the button is let be');
  const places = () => t.wrote(/__prefs/).map(a => (typeof a.body === 'string' ? JSON.parse(a.body) : a.body || {}).place).filter(Boolean);
  await t.move(5000); const told = places();
  t.eq(told.map(p => [p.path, p.i]), [[BOOK, 4]], 'the place this device read to, which the server has not, is told to it, once');
  await t.see(() => localStorage.setItem('bk_lvl:fa:chunks', 'Pieces')); await t.move(5000);
  t.eq(places().length, told.length, 'a level’s name written on a reader is no place in the book');
  await hear(t); await t.open('/'); await t.move(2000);
  t.ok((await heard(t)).some(e => e[0] === 'bk_cont') || (await kept(t, ['bk_cont']))[0] === '0', 'a page with no such button keeps it for one that has');
});
page('what the page writes', {scene: 'settings/prefs, none', form: 'desk', storage: {'bk_lvl:fr:vocal': 'Avant', 'bk_lvl:fr:chunks': MANY, bk_nogloss: '1'}, refusals: [/timings\.json/]}, async t => {
  await hear(t); await t.open(t.notes.reader); await t.move(2000);
  const first = await sent(t);
  t.eq([first['bk_lvl:fr:vocal'], 'bk_lvl:fr:chunks' in first, 'bk_nogloss' in first], ['Avant', false, false], 'what this device had is sent, but for what the server would not keep');
  await heard(t);
  await t.see(([wide, many]) => { for (const [k, v] of [['bk_lvl:es:vocal', wide.repeat(12)], ['bk_lvl:es:chunks', wide.repeat(13)], ['bk_lvl:it:chunks', many], ['bk_lvl:es:bare', ''], ['bk_lvl:../x', '1'], ['bk_nogloss', '0'], ['bk_cont', '1'], ['bk_cont', 'maybe'], ['bk_stopbnd', '1']]) localStorage.setItem(k, v); }, [wide, MANY]);
  t.eq(await sent(t), {'bk_lvl:es:vocal': wide.repeat(12), 'bk_lvl:es:bare': '', bk_cont: '1', bk_stopbnd: '1'}, 'and what it writes afterwards; twelve letters are twelve in any script');
  t.eq(await heard(t), [], 'which is not announced back to it');
  await t.see(() => { for (const [k, v] of [['bk_lvl:it:vocal', 'Frase'], ['bk_cont', '0'], ['bk_nogloss', '1'], ['bk_lvl:../x', '1']]) window.dispatchEvent(new StorageEvent('storage', {key: k, newValue: v})); });
  t.eq(await heard(t), [['bk_lvl:it:vocal', 'Frase'], ['bk_cont', '0']], 'a change in another tab of this browser is announced');
  t.eq(await sent(t), {'bk_lvl:it:vocal': 'Frase', bk_cont: '0'}, 'and sent');
  // a browser that keeps its own setItem: what changed is found when the page comes back to the front
  await t.see(() => { const f = document.createElement('iframe'); f.hidden = true; document.body.append(f); const own = f.contentWindow.localStorage; own.setItem('bk_lvl:ja:vocal', 'Ruby'); own.removeItem('bk_lvl:fr:vocal'); f.remove(); });
  await t.see(() => { document.dispatchEvent(new Event('visibilitychange')); });
  const swept = await sent(t);
  t.eq([swept['bk_lvl:ja:vocal'], swept['bk_lvl:fr:vocal']], ['Ruby', ''], 'what changed behind the page’s back is sent when it comes to the front, a name taken away as an empty one');
});

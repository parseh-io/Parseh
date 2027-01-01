// SPDX-License-Identifier: GPL-3.0-or-later
/* HOW A WORD IS SAID, WHERE THE DICTIONARY LACKS IT (lib/soundlist.py, lib/parseh.js): the list's sound with its one mark, in a
   book's and a video's panel, in the sheet over a book on another device, in the Vocabulary lists; and the list on the
   Reading help, taken away.  Scene: scenes/dictionary-sounds.py. */
import { page } from '../stage.mjs';
import { film, PLAYER, point, pointFilm } from './dictionary-kit.mjs';
/* global ParsehVocabReader, ParsehPlayer */

const SCENE = {scene: 'dictionary-sounds', refusals: PLAYER.refusals, storage: PLAYER.storage}, MARK = 'sound from KaamelDict';
/* a word's row in the open panel, as it is drawn */
const row = (t, where, word) => t.see(([where, word]) => {
  const n = s => (s || '').replace(/[‌‍]/g, '').replace(/\s+/g, ' ').trim(), d = [...document.querySelectorAll(where + ' .dw')].find(d => n(((d.querySelector('.dwd') || {}).firstChild || {}).textContent) === n(word)); if (!d) return null;
  const m = d.querySelector('.p-src'), s = m && getComputedStyle(m), r = m && m.getBoundingClientRect();
  return {text: n(d.textContent), mark: m && n(m.textContent), style: s && s.fontStyle, px: s && parseFloat(s.fontSize), inside: !!r && r.left >= -.5 && r.right <= innerWidth + .5, bdi: !!d.querySelector('.dnomean bdi'), hits: d.querySelectorAll('.dhit').length};
}, [where, word]);
async function holds(t, where) {
  const e = await row(t, where, 'ادوارد'), h = await row(t, where, 'حیفا'), m = await row(t, where, 'مهر'), d = await row(t, where, 'در');
  t.has(e.text, 'edvārd', 'a word the dictionary lacks: the list\'s sound');
  t.eq([e.hits, e.mark, e.style, e.inside, e.bdi], [0, MARK, 'normal', true, true], 'with one mark that says whose it is, upright, inside the screen, and each form tried set apart');
  t.ok(e.px >= 11.4, 'large enough to be read', e.px);
  t.has(e.text, 'no meaning', 'and it says that there is no meaning');
  t.has(h.text, 'hayfā', 'another: its own'); t.eq(h.mark, MARK, 'marked too');
  t.has(m.text, 'mehr', 'one said in two ways: the first'); t.has(m.text, 'mohr', 'and the other is offered');
  t.eq(d.mark, null, 'a word nothing holds has no mark'); t.has(d.text, /not found|no meaning/, 'and is said to have no meaning');
}
const CLOUD = '#cloud:not([hidden])';

page('sounds: a book', SCENE, async t => { await point(t, t.notes.sentence, CLOUD + ' .dw', t.notes.reader); await holds(t, CLOUD); });
page('sounds: a video', SCENE, async t => { await film(t); await pointFilm(t, t.notes.sentence, CLOUD + ' .dw', t.notes.film); await holds(t, CLOUD); });
for (const width of [390, 320])
  page(`sounds: a book on another device, ${width} px`, {...SCENE, form: 'mobile'}, async t => {
    await t.resize(width, 800);
    await point(t, t.notes.sentence, '.m-dsheet .dw', t.notes.reader);
    await holds(t, '.m-dsheet');
    t.ok(await t.sideways() <= 0, 'and nothing is wider than the screen', await t.sideways());
  });

for (const kind of ['book', 'video']) for (const away of [false, true])
  page(`sounds: the Vocabulary list of a ${kind}${away ? ', the computer not answering' : ''}`, SCENE, async t => {
    if (kind === 'video') await film(t);
    await t.open(kind === 'book' ? t.notes.reader : t.notes.film);
    const asks = () => t.wrote(/lookup$/).filter(a => a.body.sounds).length;
    if (away) t.holdAnswer(/POST .*lookup$/, {lose: 'before'});
    await t.see(kind => { (kind === 'book' ? ParsehVocabReader.panel : ParsehPlayer.vocab.panel()).open(); }, kind); await t.settle();
    let was = 0;
    if (kind === 'video') { was = asks(); await t.see(() => { [...document.querySelectorAll('.vocab-wrap button')].find(b => b.textContent.trim() === 'Whole video').click(); }); await t.settle(); }
    await t.move(2000);
    const line = w => t.see(w => { const l = [...document.querySelectorAll('.vocab-wrap .vr-head, .vocab-wrap li')].find(x => (x.querySelector('.vr-w') || {}).textContent === w), m = l && l.querySelector('.vr-looked .p-src'), s = m && getComputedStyle(m);
      return l && {sound: (l.querySelector('.vr-looked .vr-rom') || {}).textContent || '', mark: m && m.textContent, style: s && s.fontStyle, legible: !!s && parseFloat(s.fontSize) >= 11.4}; }, w);
    t.eq(asks() - was, 1, 'its words\' sounds are asked for once');
    const none = {sound: '', mark: null, style: null, legible: false}, has = sound => ({sound, mark: MARK, style: 'normal', legible: true});
    t.eq([await line('ادوارد'), await line('حیفا')], away ? [none, none] : [has('edvārd'), has('hayfā')], away ? 'and the list is as it was, with nothing said' : 'a word whose line gives no sound has the list\'s, marked');
  });

const LIST = '[data-list]';
const find = t => t.see(() => { const r = [...document.querySelectorAll('.it')].find(r => /KaamelDict/.test(r.textContent)); if (!r) return ''; r.setAttribute('data-list', ''); return r.textContent.replace(/\s+/g, ' '); });
for (const width of [1280, 390])
  page(`sounds: the list on the Reading help, ${width} px`, SCENE, async t => {
    await t.resize(width, 900);
    await t.open('/settings/reading-help/');
    const said = await find(t);
    t.has(said, 'Sounds of words the dictionary lacks', 'its row says what it is');
    t.has(said, /For example \u2068?اتومبیل\u2069? is said otomobil/, 'with an example'); t.lacks(said, '<', 'in words alone');
    t.has(said, 'GPL', 'its licence'); t.has(said, 'Sharif', 'and whose it is'); t.has(said, 'Installed', 'and that it is here');
  });
page('sounds: the list taken away', SCENE, async t => {
  await t.open('/settings/reading-help/');
  await find(t);
  await t.press(LIST + ' [data-remove]');
  await find(t);
  await t.press(LIST + ' .ask [data-yes]');
  const said = await find(t);
  t.has(said, 'Get it', 'Remove, once asked: it is offered again'); t.lacks(said, 'Installed', 'and no longer said to be here');
  await point(t, t.notes.sentence, CLOUD + ' .dw', t.notes.reader);
  const e = await row(t, CLOUD, 'حیفا');
  t.eq(e.mark, null, 'and a book\'s panel marks nothing'); t.lacks(e.text, 'hayfā', 'and has no such sound');
});

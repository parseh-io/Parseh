// SPDX-License-Identifier: GPL-3.0-or-later
/* A TRANSLATOR THAT REFUSES FOR LACK OF MEMORY, SAID WHERE IT WAS ASKED (lib/ct2translate.py memory_check, lib/mt.js failNode): its own
   sentence with the figures, the smaller translators of the pair, and the way to them; in a book, a video and the Words door, on the
   computer, in a device's browser and in the app.  1 GB is free (scenes/glosses-machine.py, "short"). */
import { page } from '../stage.mjs';
import { film, PLAYER, point, pointFilm } from './dictionary-kit.mjs';
import { current } from '../../lib/words_answer.mjs';
/* global openChunk, sideShow */

const at = (form, more = '') => ({scene: `glosses-machine/short${more}${form === 'phone' ? ', on a device' : ''}`, form, storage: {...PLAYER.storage, bk_dict: '1'}, refusals: [/timings\.json/, /waveform\.json/, /synonyms\.en\.json/, /mt\/api\/translate$/]});
const NAME = 'The made-up translator that needs much memory', SAID = NAME + ' needs about 2.9 GB of memory while it works, and this computer has 1.0 GB free now. Close a program or two and ask again, or use another translator for this pair.';
const NEXT = 'Other translators for this pair: Mozilla’s translation models, which runs inside the reader itself; quickmt, which needs about 650 MB while it works. Settings → Reading help offers them, with their download sizes.';
const APP = 'Another translator for this pair: Mozilla’s translation models, which runs inside the reader itself. Settings → Reading help offers it, with its download size.';
const TEXT = 'سگ می‌خوابد.', PANEL = ':is(#cloud:not([hidden]), .m-dsheet)';
const way = (form, p) => (form === 'phone' ? '/m/settings/reading/' : '/settings/reading-help/') + '#translators-' + p;
async function refused(t, scope, form, p = 'fa-en', is = '') {
  const f = await t.see(s => [...document.querySelectorAll(s)].flatMap(e => [...e.querySelectorAll('[data-mt-failed]')]).map(d => ({kind: d.getAttribute('data-mt-failed'), why: (d.querySelector('.mtwhy') || {}).textContent, next: ((d.querySelector('.mtnext') || {}).textContent || '').trim(),
    href: (d.querySelector('a[data-mt-settings]') || {getAttribute: () => ''}).getAttribute('href'), smaller: (d.querySelector('[data-mt-smaller]') || {getAttribute: () => ''}).getAttribute('data-mt-smaller'), vague: /could not be run/.test(d.textContent)})), scope);
  t.eq(f, [{kind: 'memory', why: SAID, next: form === 'phone' ? APP : NEXT, href: way(form, p), smaller: form === 'phone' ? 'mozilla' : 'mozilla quickmt', vague: false}], is + 'the rule\'s own sentence, the translators that need less, and the way to them');
}
const book = t => point(t, TEXT, PANEL + ' .dmt', t.notes.Persian.reader);
for (const form of ['desk', 'mobile', 'phone']) {
  page('memory: in a book, ' + form, at(form), async t => {
    await book(t); await refused(t, PANEL, form);
    if (form === 'mobile') return;
    if (form === 'desk') {
      const f = await t.later('what the log was told');
      t.eq([f[0].slice(0, 3), f[0][3].startsWith(NAME + ' needs about 2.9 GB')], [['shortline', 'fa', 'en'], true], 'the computer\'s log says it too');
      t.eq(await t.see(x => fetch('/mt/api/translate', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({provider: 'shortline', from: 'fa', to: 'en', texts: [x]})}).then(async r => [r.status, await r.json()]), TEXT),
        [502, {ok: false, error: SAID, refusal: {kind: 'memory', need: 2856000000, free: 1000000000}}], 'what the page is answered: the sentence, and its figures beside it');
    }
    await t.press(PANEL + ' a[data-mt-settings]');
    t.eq(await t.see(() => location.pathname), way(form, '').split('#')[0], 'the way to them, pressed, goes there');
    const r = await t.see(() => { const b = document.querySelector('#translators-fa-en').getBoundingClientRect(), s = id => { const e = document.querySelector(`[data-row="model:fa-en~${id}"], [data-item="model:fa-en~${id}"]`); return e && e.textContent.replace(/\s+/g, ' '); }; return {seen: b.top > -1 && b.top < innerHeight, quickmt: s('quickmt'), nllb: s('nllb'), short: s('shortline'), gloss: document.querySelector('select[data-gloss="fa"]').value}; });
    t.eq([r.seen, r.gloss], [true, 'en'], 'the pair\'s translators are in view');
    if (form === 'desk') {
      t.has(r.quickmt, 'needs about 650 MB of memory while it works', 'each says the memory it needs');
      t.has(r.nllb, 'needs about 2.6 GB of memory while it works, and asks for 2.9 GB free before it starts (this computer has 1.0 GB of memory free now)', 'beside what must be free, and what is');
      t.has(r.short, 'asks for 2.9 GB free before it starts', 'the one that refused, with its own figure');
    } else t.has(r.short, 'Needs about 2.6 GB of memory while it works, and asks for 2.9 GB free before it starts (1.0 GB of memory free now).', 'the one that refused: what it needs, and what is free');
  });
  page('memory: in a video, ' + form, at(form), async t => {
    await film(t); await pointFilm(t, TEXT, PANEL + ' .dmt', t.notes.Persian.film); await refused(t, PANEL, form);
  });
  page('memory: in the Words door, ' + form, at(form, ', type 1'), async t => {
    await t.open(t.notes.study);
    t.eq((await current(t)).unit, 'forno', 'a sentence nobody translated');
    await t.press('[data-wd-machine-go]'); await refused(t, '[data-wd-machine-failed]', form, 'it-en', 'its reading asked for: ');
    await t.press('#study-stage .ex-blank'); await t.press('#study-stage .ex-cloud .ex-cloud-pick'); await t.press('#btn-check');
    await t.press('[data-wd-live-go="here"]'); await refused(t, '[data-wd-live-failed]', form, 'it-en', 'after the answer, translated here: ');
  });
}
page('memory: in a phrase\'s editor', at('desk'), async t => {
  await t.open(t.notes.Persian.reader);
  await t.see(() => { const r = document.querySelector('.pass.p2 .row[data-c]'); openChunk(+r.dataset.c, r); sideShow(true); }); await t.settle();
  await refused(t, '#chside', 'desk');
  await t.resize(700, 900); await refused(t, '#chside', 'desk', 'fa-en', '700 px wide: ');
});
page('memory: enough of it', at('desk'), async t => {
  await t.later('8 GB are free'); await book(t);
  t.eq([await t.text(PANEL + ' .dmt .mtout'), await t.count(PANEL + ' [data-mt-failed]')], ['THE LINE OF THE MADE-UP TRANSLATOR THAT NEEDS MUCH MEMORY', 0], 'the line is made, and nothing is refused');
});

// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT COMES FROM THE WRITTEN ENTRIES IS SAID TO (lib/words.js): on a word's page, in the cloud of a word, on the pair's page when the pack is behind
   them.  How the builder takes them: tests/test_written_words.py. */
import { page } from '../stage.mjs';
import { faint, theme } from '../../lib/words_read.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-written/' + scene, form, open: true});
const flat = x => (x || '').replace(/\s+/g, ' ').trim();
const WORD = '[data-wd-dicts-word-written]', NOTIN = '[data-wd-dicts-notin]', SAYS = [WORD, NOTIN, '[data-wd-written]'].join(',');
const reads = async (t, name) => { for (const th of ['light', 'dark']) { await theme(t, th); t.eq(await faint(t, SAYS), [], `${name}: its lines read, ${th}`); } };

for (const [form, a] of [['desk', ''], ['phone', 'app/']]) {
  page('written: a word in no dictionary, ' + form, at(a + 'a word in no dictionary', form), async t => {
    t.eq(flat(await t.text(WORD)), 'Not in the dictionary: this word comes from the written entries (an AI model’s, checked by another).', form + ': it says where the word comes from');
    t.has((await t.texts(NOTIN)).map(flat).join(' '), /“certainly”.*a written entry \(AI model\) names it/, form + ': and its meaning');
    t.eq([flat(await t.text('[data-wd-written-head]')), await t.shown('[data-wd-written]')], ['Written entries (AI model) — not a published dictionary', true], form + ': the entry stands under a heading of its own');
    await reads(t, form);
  });
  page('written: a meaning in no dictionary, ' + form, at(a + 'a meaning in no dictionary', form), async t => {
    t.eq([await t.count(WORD), await t.count('[data-wd-dent]') > 0], [0, true], form + ': a word the dictionary has is not said to come from them, and its entry is shown');
    t.has((await t.texts(NOTIN)).map(flat).join(' '), /“job”.*a written entry \(AI model\) names it/, form + ': the meaning only they have is');
    await reads(t, form + ', a meaning');
  });
}
const BEHIND = '[data-pack-state="behind"]';
page('written: the pack is as new as they are', at('the pair'), async t => t.eq(await t.count(BEHIND), 0, 'nothing is said'));
page('written: more was written since', at('the pair, more entries written'), async t => {
  t.has(flat(await t.text(BEHIND)), /the written entries \(an AI model's\) were enlarged or changed after the pack was built.*build it again/, 'the pack is said to be behind, and to be built again');
  t.eq(await t.see(() => [...document.querySelectorAll('button')].filter(b => /^(Build the practice pack|Build it|Build) again/.test(b.textContent.trim()) && b.getClientRects().length).length > 0), true, 'with the button that does it');
});
page('written: a pack built before Parseh read them', at('the pair, an older pack'), async t => {
  t.has(flat(await t.text(BEHIND)), 'before Parseh read the written entries (an AI model\'s, checked) for meanings and words its sentences may earn', 'a language that has them: the pack is behind');
});
page('written: a pack of a language that has none', at('the pair with none written'), async t => {
  t.eq((await t.texts(BEHIND)).filter(x => x.includes('written entries')), [], 'nothing is said of them');
});

const S = '#study-stage ', CLOUD = '[data-wd-cloud]', SRC = CLOUD + ' [data-wd-written-src]';
page('written: the cloud of a word, on a device with no dictionary', at('app/study', 'phone'), async t => {
  const word = async w => { await t.key('Escape'); await t.see(([s, w]) => { document.querySelectorAll('[data-here]').forEach(e => e.removeAttribute('data-here')); [...document.querySelectorAll(s)].find(e => e.textContent.trim() === w).setAttribute('data-here', ''); }, [S + '[data-wd-sentence] .wd-w', w]); await t.press('[data-here]'); };
  if (await t.shown(S + '.ex-option')) await t.press(S + '.ex-option[data-correct="1"]');
  else await t.fill(S + '.ex-typed-input', 'x');
  await t.press('#btn-check');
  await word('قطعا');
  t.eq([flat(await t.text(SRC)), await t.count(CLOUD + ' [data-wd-dicts-src]')], ['Written by an AI model, checked by a second · Licences', 0], 'a written word: one line of credit, and no dictionary\'s');
  t.eq(await t.see(s => { const a = document.querySelector(s); a.scrollIntoView({block: 'center'}); const r = a.getBoundingClientRect(); return [r.top - 12, r.top + r.height / 2, r.bottom + 12].map(y => document.elementFromPoint(r.x + r.width / 2, y) === a); }, SRC + ' a'), [true, true, true], 'its Licences takes a finger a little above and below');
  for (const th of ['light', 'dark']) { await theme(t, th); t.eq(await faint(t, SRC), [], 'and reads, ' + th); }
  let none = '';
  for (const w of [...new Set((await t.texts(S + '[data-wd-sentence] .wd-w')).map(x => x.trim()))]) if (!none && w !== 'قطعا') { await word(w); if (await t.count(CLOUD + ' [data-wd-cloud-none]')) none = await t.text(CLOUD); }
  t.has(none, 'this device has no dictionary of Persian', 'a word nothing here knows: the device has no dictionary, said');
  t.eq(await t.count(CLOUD + ' [data-lookup-ask]'), 0, 'and no other lookup is offered');
});

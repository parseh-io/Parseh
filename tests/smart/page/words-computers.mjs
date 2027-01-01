// SPDX-License-Identifier: GPL-3.0-or-later
/* A COMPUTER TAKES A LINKED COMPUTER'S PACK, AND A PACK IS DELETED (lib/words.js, lib/syncpacks.py; docs/words.md "A computer gets one too", "Deleting a
   pack").  What a sync brings and what it holds back: tests/test_sync_packs.py. */
import { page } from '../stage.mjs';
import { nth } from '../../lib/words_answer.mjs';

const at = form => ({scene: 'words-computers/pair', form, open: true});
const GET = '[data-wd-get]', NOW = '[data-pack-state="current"]', DEL = '[data-wd-pack-delete]', SHEET = '.wd-sheet';
const primary = (t, s) => t.see(s => [...document.querySelectorAll('[data-status] ' + s + ', [data-wd-needs] ' + s)].map(b => b.classList.contains('wd-primary')), s);
const pack = async t => (await t.get('/words/api/state?code=it&gloss=en')).pack;
for (const form of ['desk', 'mobile']) page(`computers: a pack the office has, ${form}`, at(form), async t => {
  t.eq([(await t.later('on the disk'))[0], await t.count(NOW)], [false, 0], form + ': a sync does not bring by itself a pack one does not have');
  t.has(await t.text(GET), /^Get it from the office · \d/, form + ': the page offers it, and says how much it is');
  t.has(await t.text('[data-pack-state="missing"]'), /already built.*get the sentences and build one here/s, form + ': it says that the office has it built, and that one can be built here');
  t.eq([await primary(t, GET), await primary(t, '[data-get-corpus]'), await t.count('[data-status] .wd-primary, [data-wd-needs] .wd-primary')], [[true], [false], 1], form + ': taking it is the first choice, the sentences stay beside it');
  t.ok(await t.see(([a, b]) => { const r = s => document.querySelector(s).getBoundingClientRect(); return r(a).top < r(b).top || r(a).top === r(b).top && r(a).left < r(b).left; }, [GET, '[data-get-corpus]']), form + ': and stands first');
});
page('computers: taken, and kept up to date', at('desk'), async t => {
  await t.press(GET);
  await t.move(4000);
  t.has(await t.text(NOW), /^Ready, built on the office and fetched/, 'one press brings it, and the page says where it was built');
  t.eq([await t.count(GET), await t.count(DEL)], [0, 1], 'nothing more to take; it can be deleted');
  const before = (await pack(t)).words;
  await t.move(60000);
  await t.later('the office builds it again');
  await t.later('a sync');
  const p = await pack(t);
  t.eq([p.words - before, p.state, p.fetched_from], [2, 'current', 'the office'], 'the office builds it again: the next sync brings the new one, unasked');
});
page('computers: taken, but made by older rules', at('desk'), async t => {
  await t.press(GET);
  await t.move(4000);
  await t.later('by older rules');
  await t.reload();
  const OLD = '[data-pack-state="behind"]', AGAIN = '[data-get-corpus][data-and-build]';
  t.eq([await t.attr(OLD, 'data-pack-action'), /a0\.8\.3 rules/.test(await t.text(OLD)), /needs the sentences/.test(await t.text(OLD))], ['build', true, true], 'it says that it is behind, by which rules, and what building it again needs');
  t.eq([await primary(t, AGAIN), await t.see(s => document.querySelector(s).tagName, AGAIN)], [[true], 'BUTTON'], 'a button of the page gets them and builds it');
  t.lacks(await t.text('[data-status]'), /python|install\.sh|\$ /, 'there is no command to copy');
});
page('computers: a pack deleted', at('desk'), async t => {
  await t.press(GET);
  await t.move(4000);
  await t.later('a word learnt');
  await t.press(DEL);
  const w = await t.text(SHEET);
  t.eq([/Delete the practice pack\?/.test(w), /What you learned stays/.test(w), /settings/.test(w)], [true, true, true], 'it asks first, and says that what one learnt and the settings stay');
  t.lacks(w, /sentences stay|its sentences|reading help/, 'it says nothing of sentences this computer does not have');
  await t.press(await nth(t, SHEET + ' button', 0, 'Keep it'));
  t.eq([await t.count(SHEET), (await t.later('on the disk'))[0]], [0, true], 'kept, it is still here');
  await t.press(DEL);
  await t.press('[data-wd-pack-delete-go]');
  t.eq(await t.later('on the disk'), [false, true], 'deleted, the pack goes and what one learnt stays');
  t.has(await t.text(GET), /^Get it from the office/, 'the page offers it again');
  await t.later('a sync');
  t.eq((await t.later('on the disk'))[0], false, 'the next sync does not bring it back');
});

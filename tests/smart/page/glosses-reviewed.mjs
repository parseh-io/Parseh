// SPDX-License-Identifier: GPL-3.0-or-later
/* A REVIEW FROM ITS OPENING TO ITS TAKE BACK (lib/glossreview.js, lib/glossreview.py), in a reader, in the player and on a
   text: how much the assistant reads, the folder and the request, an assistant's answers taken in, the gloss changed and
   changed back; the glosses that are not Parseh's as they stand; a folder's ceiling.  What the assistant writes is a step
   of the scene (scenes/glosses-review.py).  How the dialog looks and how it takes a stretch: page/glosses-review.mjs. */
import { page } from '../stage.mjs';
import { film, PLAYER } from './dictionary-kit.mjs';
import { clip, rowTest } from './glosses-kit.mjs';

const BOX = '.pr-box', opts = {scene: 'glosses-review/answered', refusals: [...PLAYER.refusals, /api\/review\/prepare$/, /timings\.json/, /waveform\.json/, /film\/wave$/, /\/mt\/[^/]+\/meta\.json$/, /region\/prompt$/], storage: PLAYER.storage};
const flat = async (t, sel = BOX) => (await t.text(sel)).replace(/\s+/g, ' ').trim();
const buttons = t => t.see(() => [...document.querySelectorAll('.pr-box button')].map(b => b.textContent.trim()));
async function button(t, words) { const n = await t.see(w => { document.querySelectorAll('[data-asked]').forEach(e => e.removeAttribute('data-asked')); const b = [...document.querySelectorAll('.pr-box button')].find(b => b.textContent.trim() === w); if (b) b.setAttribute('data-asked', ''); return !!b; }, words); if (!n) throw Error(`no button "${words}" among ${await buttons(t)}`); await t.press('[data-asked]'); }
const levels = t => t.see(() => [...document.querySelectorAll('.pr-level')].map(r => ({id: r.dataset.prLevel, on: r.querySelector('input').checked, n: +(/^(\d+) passages?, about [\d,]+ tokens/.exec(r.querySelector('.pr-count').textContent) || [0, 0])[1]})));
const count = (t, id) => t.text(`.pr-level[data-pr-level=${id}] .pr-count`), level = (t, id) => t.press(`.pr-level[data-pr-level=${id}] label`);
const status = t => t.text(BOX + ' p.pr-dim[role=status]');
const stretch = async t => { await t.see(() => document.querySelector('#rgn').click()); await t.settle(); await t.see(() => document.querySelector('#rgreview').click()); await t.settle(); };

const WHERE = {
  book: {to: t => t.open(t.notes.reader), ask: stretch, says: t => t.see(() => document.body.textContent.includes('AS REVIEWED'))},
  video: {to: async t => { await film(t); await t.open(t.notes.film); }, ask: stretch},
  text: {to: t => t.open(t.notes.text), ask: async t => { await t.see(() => [...document.querySelectorAll('button')].find(b => b.textContent.includes('Have an AI assistant review')).setAttribute('data-review', '')); await t.press('[data-review]'); }, says: t => t.see(() => document.body.textContent.includes('AS REVIEWED'))},
};
for (const [what, W] of Object.entries(WHERE))
  rowTest(`glosses: a review of a ${what}, answered`, opts, async t => {
    await W.to(t); await W.ask(t);
    t.eq(await t.count(BOX), 1, 'one dialog');
    const ls = await levels(t);
    t.eq([ls.map(l => l.id), ls.map(l => l.on)], [['doubted', 'odd', 'all'], [true, false, false]], 'three ways to go about it, the least one chosen');
    t.ok(ls[0].n > 0 && ls[1].n >= ls[0].n && ls[2].n >= ls[1].n, 'each says what it would send, the wider the more', ls);
    t.has(await status(t), new RegExp(`^That is ${ls[0].n} passages?, about [\\d,]+ tokens`), 'and the line under them says it of the one chosen');
    await level(t, 'all');
    t.eq([(await levels(t)).map(l => l.on), await t.count('#pr-kshare')], [[false, false, true], 0], 'everything chosen: there is no limit to set');
    if (what === 'text') t.has(await status(t), 'That is 4 passages', 'the line follows');
    await level(t, 'doubted');
    await button(t, 'Prepare the folder');
    const f = await t.later('the folder'), at = (await t.text(BOX + ' .pr-path')).trim(), ask = (await t.text(BOX + ' .pr-request')).trim();
    t.eq([at, f.asked.length, f.skill], [f.at, ls[0].n, true], 'the folder is where it is said to be, with those passages and how to answer');
    t.has(f.says, /^Parseh request · parseh-review/, 'its first line asks for the review'); t.has(f.says, 'level: only what Parseh doubted', 'and says how much was asked');
    t.has(ask, /^Parseh request · parseh-review · /, 'the request to give the assistant'); t.ok(ask.endsWith('folder: ' + at), 'which names the folder', ask);
    await button(t, 'Copy the request');
    t.eq(await clip(t), ask, 'copied, it is that line');
    const n = await t.later('an assistant corrects the first and keeps the rest');
    await button(t, 'Take the answers in');
    const said = await flat(t);
    t.has(said, `Taken in: 1 changed, ${n - 1} found right, 0 not taken in`, 'the answers are taken in, and counted');
    t.has(said, new RegExp(`Changed by the review:.*${f.asked[0]}.*AS REVIEWED.*choice: the other share fits`), 'the change is listed, with its reason');
    if (what !== 'text') t.has((await t.later('the files'))[what], 'AS REVIEWED', 'the file has the new gloss');
    await button(t, 'Close');
    if (W.says) t.eq(await W.says(t), true, 'and so has the page');
    if (what === 'video') await t.open(t.notes.film);
    await W.ask(t);
    await button(t, 'Take back');
    t.eq((await buttons(t)).includes('Take back'), false, 'taken back, the list is empty');
    if (what !== 'text') t.lacks((await t.later('the files'))[what], 'AS REVIEWED', 'and the file has the gloss it had');
    else {
      await level(t, 'all'); t.page.once('dialog', d => d.accept()); await button(t, 'Prepare the folder again');
      t.has(await flat(t), 'at “Everything”', 'asked for everything, the folder is made again');
      t.eq((await t.later('the folder')).asked, ['Il gatto', 'dorme.', 'Il cane', 'abbaia.'], 'with every phrase, in order');
      await t.later('an assistant keeps them all'); await button(t, 'Take the answers in');
      t.has(await flat(t), '0 changed, 4 found right', 'all found right');
      t.eq([await t.texts('.pr-count'), await t.see(() => [...document.querySelectorAll('.pr-box button')].find(b => b.textContent === 'Prepare the folder again').disabled)],
        [['nothing doubted is left here', 'none left: a review has read them', 'none left: a review has read them'], true], 'read once, nothing is left to send');
      t.page.once('dialog', d => d.accept());
      await button(t, 'Remove this review folder');
      t.eq([await t.count(BOX + ' .pr-request'), await t.later('is the folder there')], [0, false], 'the folder is removed');
    }
  });

page('glosses: a review opened in the app, and from another device', opts, async t => {
  await t.open(t.notes.reader); await stretch(t); await button(t, 'Prepare the folder');
  await t.later('an assistant corrects the first and keeps the rest'); await button(t, 'Take the answers in'); await button(t, 'Close');
  /* the app's clock over the page, and its Back */
  await t.see(() => { window.backs = []; window.ParsehPage = {pushBack: f => { backs.push(f); return f; }, popBack: f => { backs = backs.filter(x => x !== f); }}; document.documentElement.style.setProperty('--app-inset-top', '40px'); });
  await t.later('asked from another device');
  await stretch(t);
  t.near(Math.min(40, await t.see(() => document.querySelector('.pr-box').getBoundingClientRect().top)), 40, 0, 'the dialog begins under the phone\'s clock');
  const strip = await t.see(() => {
    const box = document.querySelector('.pr-box'), back = document.querySelector('.pr-back'), tall = document.createElement('div'); tall.style.height = '3000px'; box.appendChild(tall); back.scrollTop = 1500;
    const r = box.getBoundingClientRect(), at = y => !!document.elementFromPoint(r.left + r.width / 2, y).closest('.pr-box'), got = [back.scrollTop > 1000, at(20), at(60)]; tall.remove(); back.scrollTop = 0; return got; });
  t.eq(strip, [true, false, true], 'and a long one, scrolled, stays under it');
  const there = await buttons(t);
  t.eq([there.includes('Take the answers in'), there.filter(b => /Take back|Remove this|Open the folder/.test(b))], [true, []], 'another device may take the answers in, and not take back, remove or open a folder that is not on it');
  t.eq(await t.see(() => { const n = backs.length, took = n && backs.pop()(); return [n, took, !!document.querySelector('.pr-box')]; }), [1, true, false], 'the app\'s Back closes the dialog, and not the page');
  await t.see(() => document.querySelector('#rgreview').click()); await t.settle();
  await button(t, 'Close');
  t.eq(await t.see(() => backs.length), 0, 'closed by its button, it leaves no Back behind');
});
page('glosses: the glosses a review leaves out, and a folder\'s ceiling', opts, async t => {
  const held = await t.later('glossed before Parseh kept its line');
  await t.open(t.notes.reader); await stretch(t);
  t.eq([held > 1, (await count(t, 'all')).slice(0, 4), await t.see(() => document.querySelector('#pr-older').checked)], [true, 'none', false], 'glosses Parseh cannot tell from a person\'s are left out');
  t.has(await t.text('[data-pr-older]'), `${held} glosses here were written before Parseh kept its own line`, 'and it says so');
  await t.press('label[for=pr-older]');
  t.has(await count(t, 'all'), new RegExp(`^${held} passages`), 'ticked, they are counted'); t.eq(await t.see(() => document.querySelector('#pr-older').checked), true, 'and the tick stays');
  const n = await t.later('every phrase glossed by Parseh, one of them changed by a person');
  await t.open(t.notes.reader); await stretch(t); await level(t, 'all');
  t.has(await count(t, 'all'), new RegExp(`^5 of ${n - 1} passages now, about [\\d,]+ tokens; the next 5 once these answers are taken in$`), 'more than a folder holds: so many now, and the next after them');
  t.has(await status(t), ' A folder holds 5: take these answers in, and the next 5 are offered here.', 'said again under it');
  t.eq(await t.text('[data-pr-whose]'), `${n - 1} are Parseh’s own as they stand. 1 was written or changed by you or by an assistant, and is never sent.`, 'the one a person changed is not sent');
  await button(t, 'Prepare the folder'); await t.later('an assistant corrects the first and keeps the rest'); await button(t, 'Take the answers in');
  t.eq((await levels(t)).map(l => l.on), [false, false, true], 'taken in, the same choice goes on');
  t.has(await count(t, 'all'), new RegExp(`^5 of ${n - 6} passages now, .*; 4 more found right already$`), 'with the next ones');
  t.eq(await t.text('[data-pr-whose]'), `${n - 2} are Parseh’s own as they stand. 1 was corrected by an assistant already and is not sent again; Take back returns one to Parseh’s line. 1 was written or changed by you or by an assistant, and is never sent.`, 'and the numbers add up');
});

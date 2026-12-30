// SPDX-License-Identifier: GPL-3.0-or-later
/* YOUR OWN PROMPTS, in the menu of the row beside a prompt (lib/llmrow.js, lib/prompts.py), on every page that has the row:
   one written, changed, kept under another name, chosen, copied, remembered and deleted; what is copied is Parseh's words and
   then yours, or yours alone, Parseh's own answer and data after them, and what the server makes of the same request. */
import { addPage, ALONE, askPlayer, askReader, copied, DIALOG, dialog, OPTS, player, points, rowOf, rowTest, sheet, stretchOfFilm, tidyPage, value } from './glosses-kit.mjs';
/* global ParsehLLMRow, ParsehRoundTrip */

const WHOLE = 'ZZWHOLE the instructions this test writes, alone.', ADDED = 'ZZADDED the rule this test writes.', EDITED = 'ZZEDITED the rule, written again.', PARSEH = 'Parseh’s';
/* a button by its words, in `scope` */
const button = async (t, scope, words) => {
  const at = await t.see(([s, w]) => { document.querySelectorAll('[data-asked]').forEach(e => e.removeAttribute('data-asked')); const b = [...document.querySelectorAll(s + ' button')].find(b => b.getClientRects().length && b.textContent.trim() === w); if (b) b.setAttribute('data-asked', ''); return !!b; }, [scope, words]);
  if (!at) throw Error(`no button «${words}» in ${scope}`);
  await t.press('[data-asked]');
};
const regloss = async (t, open) => { await open(t); await t.press('#rgregloss'); };
const PAGES = [
  {name: 'the studio’s prompt', surface: 'studio-doc', menu: '#llm-row', open: t => t.open(t.notes.base + '/prompt'), box: '#prompt-text', stays: true},
  {name: 'the studio’s prompt, on its own', scene: 'glosses-row/the studio on its own', surface: 'studio-doc', menu: '#llm-row', store: '/api/prompts/', open: t => t.open('/prompt'), box: '#prompt-text', stays: true},
  {name: 'the exercises’ prompt', surface: 'studio-exercises', menu: DIALOG, edit: '.ex-prompt-modal', route: /exercise-prompt$/, open: dialog},
  {name: 'a video added', surface: 'video-new', menu: '#pmenu', row: '#prow', route: /api\/prepare(\?.*)?$/, open: addPage, before: t => t.press('#prepare'), wrap: (t, x) => t.see(x => ParsehRoundTrip.withWay(x, {back: 'file'}), x)},      // the copy says how the answer comes back (lib/roundtrip.js)
  {name: 'a transcript tidied', surface: 'transcript-tidy', menu: '.se-llm', route: /api\/transcript$/, open: tidyPage},
  {name: 'a stretch of a video', surface: 'video-region', menu: '#rgpanel', route: /region\/prompt$/, open: t => regloss(t, async () => { await player(t); await t.press('#rgn'); await stretchOfFilm(t, 1, 3); })},
  {name: 'a stretch of a book', surface: 'book-region', menu: '#rgbox', route: /__region\/prompt$/, open: t => regloss(t, sheet)},
  {name: 'Ask LLM in a book', surface: 'ask', menu: '#chside', open: askReader},
  {name: 'Ask LLM in a video', surface: 'ask', menu: '#cloud .eside', open: askPlayer}];

for (const P of PAGES)
  rowTest(`prompts: your own, ${P.name}`, {scene: P.scene || 'glosses-row', refusals: [...OPTS.refusals, /prompts\/save$/, ...(P.scene ? ALONE : [])]}, async t => {
    const M = s => `${P.menu} ${s}`, HOME = P.edit || P.menu, ED = s => `${HOME} .llmrow-editor ${s}`, R = P.row || P.menu;
    const store = (what, body) => t.post((P.store || '/settings/api/prompts/') + what, {surface: P.surface, ...body}), kept = async () => (await store('list')).prompts;
    const state = () => t.see(m => { const p = document.querySelector(m + ' .llmrow-pm'), s = p.querySelector('select'); return {options: [...s.options].map(o => o.textContent), chosen: s.options[s.selectedIndex].textContent, buttons: Object.fromEntries([...p.querySelectorAll('.llmrow-pbtn')].map(b => [b.textContent, !b.disabled]))}; }, P.menu);
    const choose = async name => t.choose(M('.llmrow-pm select'), await t.see(([m, n]) => [...document.querySelectorAll(m + ' .llmrow-pm option')].find(o => o.textContent === n).value, [P.menu, name]));
    const press = async () => { if (P.before) await P.before(t); return copied(t, R); };
    const menu = async words => { await button(t, M('.llmrow-pm'), words); };
    const save = () => button(t, ED(''), 'save'), said = () => t.text(ED('.llmrow-estatus'));
    /* the prompt the server makes of the page's own last request for the one chosen */
    const routed = async id => { const sent = t.wrote(P.route).filter(a => a.body.prompt === id).pop(); if (!sent) throw Error('the page never asked with the id of the prompt chosen'); const x = (await t.post(sent.path, sent.body)).prompt; return P.wrap ? P.wrap(t, x) : x; };
    const info = await store('parseh');
    await P.open(t);

    let s = await state();
    t.eq([s.options, s.buttons], [[PARSEH], {new: true, edit: false, delete: false}], 'none yet: Parseh’s own is the menu’s only one, and it is not to be changed');
    t.has(await t.see(m => [...document.querySelectorAll(m + ' .llmrow-pbtn')].find(b => b.textContent === 'edit').title, P.menu), 'never changed', 'which the button says');
    const own = await press();
    t.lacks(own.split('\n')[0], 'custom', 'and is what is copied');
    const line = x => (x || '').split('\n').map(l => l.trim()).find(l => l.length > 25 && !l.includes('{{') && own.includes(l)) || '', mine = line(info.text), frame = info.contract ? line(info.contract) : info.frame || '';
    t.ok(mine && (frame || !info.locked), '(a line of Parseh’s instructions, and one of what stays Parseh’s, to look for)', [mine, frame]);
    const parts = (text, name, words, added) => {
      const first = text.split('\n')[0], at = text.indexOf(words), is = added ? 'added: ' : 'in place of Parseh’s: ';
      t.ok(first.startsWith(`Parseh prompt · ${P.surface} · `) && first.endsWith(' · custom: ' + name), is + 'the first line names it', first);
      t.ok(at > 0 && text.indexOf(words, at + 1) < 0, is + 'your words are there, once', at);
      t.ok(added ? text.indexOf(mine) > 0 && text.indexOf(mine) < at : !text.includes(mine), is + (added ? 'after Parseh’s' : 'and Parseh’s are not'), text.indexOf(mine));
      if (frame) t.ok(text.indexOf(frame) > at, is + 'what stays Parseh’s comes after', text.indexOf(frame));
    };

    /* one written */
    await menu('new');
    const e = await t.see(h => { const d = document.querySelector(h + ' .llmrow-editor'), l = d.querySelector('.llmrow-locked');
      return {at: document.activeElement === d.querySelector('input[type=text]'), kind: d.querySelector('input[type=radio]:checked').value, text: d.querySelector('textarea').value, langs: d.querySelector('select').options[0].textContent,
        names: [...d.querySelectorAll('.llmrow-phs button')].map(b => b.textContent), said: [...d.querySelectorAll('.llmrow-phs span')].every(s => s.textContent.length > 5), locked: l.getClientRects().length ? l.textContent : '', edge: getComputedStyle(l).borderTopStyle}; }, HOME);
    t.eq([e.at, e.kind, e.text, e.langs], [true, 'added', '', 'every language'], 'new: an empty one, added to Parseh’s, for every language, the keyboard on its name');
    t.eq([e.names.length, e.names.includes('{{LANGUAGE}}'), e.said], [info.placeholders.length, true, true], 'with each name Parseh fills in, and what it is');
    t.ok(e.locked.includes(info.data) && (!info.contract || e.locked.includes(info.contract.trim().slice(0, 40))) && (!info.frame || e.locked.includes(info.frame)) && e.edge === 'dashed', 'and, greyed, what stays Parseh’s', e.locked.slice(0, 300));
    await t.fill(ED('input[type=text]'), 'ZZ added'); await t.fill(ED('textarea'), 'Gloss {{NOPE}} first.'); await save();
    t.has(await said(), '{{NOPE}} is not something Parseh fills in', 'a name Parseh does not fill in is refused, and named');
    await t.fill(ED('input[type=text]'), ''); await t.fill(ED('textarea'), ADDED); await save();
    t.has(await said(), 'name', 'and so is one with no name');
    t.eq(await kept(), [], 'and neither is kept');
    await t.fill(ED('input[type=text]'), 'ZZ added'); await save();
    s = await state();
    const [rec] = await kept();
    t.eq([await t.count(ED('')), s.options, s.chosen, s.buttons], [0, [PARSEH, 'ZZ added'], 'ZZ added', {new: true, edit: true, delete: true}], 'saved: it is in the menu, and chosen');
    t.eq([rec.name, rec.kind, await t.see(s => localStorage.getItem('parseh_llmrow_prompt_' + s), P.surface)], ['ZZ added', 'added', rec.id], 'the computer keeps it, and this device which was chosen');
    const added = await press();
    parts(added, 'ZZ added', ADDED, true);
    t.eq((await rowOf(t, R)).chars, String(points(added)), 'the size said is its own');
    if (P.route) t.eq(await routed(rec.id), added, 'it is what the server makes of that request');
    if (P.box) t.eq(await value(t, P.box), added, 'and the box shows it');

    /* changed; kept under another name */
    await menu('edit');
    t.eq([await value(t, ED('input[type=text]')), await value(t, ED('textarea'))], ['ZZ added', ADDED], 'edit: it is as it was saved');
    await t.fill(ED('textarea'), EDITED);
    t.has(await said(), 'not saved yet', 'what is typed is said not to be kept yet');
    await save();
    const edited = await press();
    t.has(edited, EDITED, 'saved again: the new words are copied'); t.lacks(edited, 'ZZADDED', 'and not the old');
    await menu('edit'); await button(t, ED(''), 'save as…');
    t.eq(await value(t, ED('.llmrow-ebar input')), 'ZZ added (copy)', 'save as: a name is offered');
    await t.fill(ED('.llmrow-ebar input'), 'ZZ added'); await button(t, ED(''), 'save the copy');
    t.has(await said(), /ZZ added.* for this already/, 'one that is taken is refused');
    await t.fill(ED('.llmrow-ebar input'), 'ZZ copy'); await button(t, ED(''), 'save the copy');
    s = await state();
    t.eq([s.options, s.chosen, (await kept()).map(p => p.name).sort()], [[PARSEH, 'ZZ added', 'ZZ copy'], 'ZZ copy', ['ZZ added', 'ZZ copy']], 'there are two, and the copy is chosen');

    /* deleted, once asked */
    await menu('delete');
    t.has((await t.text(M('.llmrow-sure'))).replace(/\s+/g, ' '), 'delete ZZ copy? it cannot be got back', 'delete asks, naming it');
    t.eq(await t.see(() => document.activeElement.textContent), 'keep it', 'the keyboard on the safe answer');
    await button(t, M('.llmrow-sure'), 'keep it');
    t.eq((await state()).options.length, 3, 'keep it: nothing changed');
    await menu('delete'); await button(t, M('.llmrow-sure'), 'delete it');
    s = await state();
    t.eq([s.options, s.chosen, (await kept()).map(p => p.name)], [[PARSEH, 'ZZ added'], PARSEH, ['ZZ added']], 'delete it: gone, and Parseh’s own is chosen');
    const back = await press();
    t.lacks(back.split('\n')[0] + (back.includes('ZZ') ? ' ZZ' : ''), /custom|ZZ/, 'and copied');

    /* in the place of Parseh's */
    const kind = async v => t.press(ED(`input[type=radio][value=${v}]`));
    await menu('new'); await kind('replace');
    t.eq(await value(t, ED('textarea')), info.text, 'in place of Parseh’s: it begins as a copy of them');
    await kind('added');
    t.eq(await value(t, ED('textarea')), '', 'which goes again if it was not touched');
    await kind('replace'); await t.fill(ED('input[type=text]'), 'ZZ whole'); await t.fill(ED('textarea'), WHOLE); await save();
    const whole = await press();
    parts(whole, 'ZZ whole', WHOLE, false);
    if (P.route) t.eq(await routed((await kept()).find(p => p.name === 'ZZ whole').id), whole, 'in place of Parseh’s: it is what the server makes of that request');
    if (/^studio/.test(P.surface)) t.ok(await t.see(s => [...document.querySelectorAll(s + ' .pp-box input')].filter(i => i.disabled).length, P.edit || '#prompt-boxes') > 10, 'and the boxes that would change Parseh’s words are greyed');
    if (P.surface === 'studio-doc') t.has(await t.text('#prompt-boxes .pp-busy'), 'your prompt is copied just as you wrote it', 'which is said');

    /* the editor in a wide and in a narrow window */
    await menu('edit');
    for (const [w, h] of [[1280, 900], [390, 844]]) {
      await t.resize(w, h);
      const g = await t.see(m => { const d = document.querySelector(m + ' .llmrow-editor'); d.scrollIntoView({block: 'start'}); const r = d.getBoundingClientRect();
        return {left: r.left, right: r.right, W: innerWidth, out: [...d.querySelectorAll('button, input, select, textarea, summary')].filter(e => e.getClientRects().length && e.getBoundingClientRect().right > r.right + 1).length, page: document.documentElement.scrollWidth,
          under: [...d.querySelectorAll('.llmrow-ebar button')].filter(b => b.getClientRects().length).map(b => { b.scrollIntoView({block: 'center'}); const q = b.getBoundingClientRect(), hit = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2); return b.contains(hit); })}; }, HOME);
      t.ok(g.left >= 0 && g.right <= g.W + .5 && !g.out && g.page <= g.W + 1 && g.under.filter(Boolean).length === g.under.length && g.under.length >= 2, `${w} px: the editor is in the window, its buttons on top, the page no wider for it`, g);
    }
    await t.resize(1280, 900);
    await t.key('Escape');
    t.eq(await t.count(ED('')), 0, 'Escape shuts it');

    /* chosen, and remembered */
    await choose('ZZ added');
    t.has((await press()).split('\n')[0], / · custom: ZZ added$/, 'one chosen in the menu is what is copied');
    if (P.stays) await t.reload(); else await P.open(t);
    t.eq((await state()).chosen, 'ZZ added', 'the page opened again: it is still chosen');
    t.has((await press()).split('\n')[0], / · custom: ZZ added$/, 'and copied');
    await choose(PARSEH);
    t.lacks((await press()).split('\n')[0], 'custom', 'Parseh’s own again: it is copied');
    t.eq(await t.see(s => localStorage.getItem('parseh_llmrow_prompt_' + s), P.surface), '', 'and remembered');
  });
rowTest('prompts: your own, a device that has chosen nothing', {at: '/studio/prompt'}, async t => {
  await t.post('/settings/api/prompts/save', {surface: 'studio-doc', name: 'ZZ theirs', kind: 'added', text: 'ZZ.'}); await t.reload();
  t.eq(await t.see(() => { const s = document.querySelector('#llm-row .llmrow-pm select'); return [s.options.length, s.options[s.selectedIndex].textContent]; }), [2, PARSEH], 'starts on Parseh’s, whatever another has written');
});

/* the menu as a page asks things of it */
rowTest('prompts: what a page can ask of the menu', {at: '/licences/', refusals: [/prompts\/list$/]}, async t => {
  await t.page.addStyleTag({url: '/lib/parseh.css'}); await t.page.addScriptTag({url: '/lib/llmrow.js'});
  const keep = async p => (await t.post('/settings/api/prompts/save', {surface: 'ask', ...p})).prompt;
  await t.see(() => { const s = document.createElement('div'); s.id = 'slot'; document.body.appendChild(s); });
  /* global row, picked */
  const mount = async opts => { await t.see(opts => { document.getElementById('slot').textContent = ''; window.picked = []; window.row = ParsehLLMRow.mount(document.getElementById('slot'), Object.assign({getText: async () => 'x', onPrompt: c => window.picked.push(c && c.name)}, opts)); }, opts); await t.settle(); };
  const state = () => t.see(() => { const m = document.querySelector('#slot .llmrow-pm'); return {prompt: row.prompt(), id: row.promptId(), picked, menu: !!m && m.getClientRects().length > 0, options: [...document.querySelectorAll('#slot .llmrow-pm option')].map(o => o.textContent)}; });
  const pick = async n => t.choose('#slot .llmrow-pm select', await t.see(n => [...document.querySelectorAll('#slot .llmrow-pm option')].find(o => o.textContent === n).value, n)), none = {prompt: null, id: '', picked: [], menu: false, options: []};
  const lang = async l => { await t.see(l => { row.setLang(l); }, l); await t.settle(); };
  await mount({surface: 'lab-menu'});
  t.eq(await state(), none, 'a place Parseh has no prompts for has no menu');
  const added = await keep({name: 'ZZ added', kind: 'added', text: 'ZZ.'}), whole = await keep({name: 'ZZ whole', kind: 'replace', text: 'ZZ {{LANGUAGE}}.'}), only = await keep({name: 'ZZ italian', kind: 'added', text: 'ZZ.', languages: ['it']});
  await mount({surface: 'ask', lang: 'fa', options: false});
  let s = await state();
  t.eq([s.menu, s.options, s.id, s.prompt], [true, [PARSEH, 'ZZ added', 'ZZ whole'], '', null], 'the prompts for this language: one for another is not among them');
  await pick('ZZ whole'); s = await state();
  t.eq([s.prompt, s.id, s.picked], [{id: whole.id, name: 'ZZ whole', kind: 'replace', languages: [], stale: false}, whole.id, ['ZZ whole']], 'which is chosen, and the page is told');
  await pick('ZZ added'); await lang('it'); s = await state();
  t.eq([s.options, s.id], [[PARSEH, 'ZZ added', 'ZZ whole', 'ZZ italian'], added.id], 'another language: its own is offered too');
  await pick('ZZ italian'); await lang('fa'); s = await state();
  t.eq([s.options, s.id, s.picked.at(-1)], [[PARSEH, 'ZZ added', 'ZZ whole'], '', null], 'and back: Parseh’s own is chosen, and the page is told');
  t.eq(await t.see(() => localStorage.getItem('parseh_llmrow_prompt_ask')), only.id, 'what this device chose last is not forgotten for that');
  await mount({surface: 'ask', lang: 'fa', options: false, menu: false});
  t.eq(await state(), none, 'a page can ask for none');
  await t.see(() => { const el = document.createElement('div'); el.id = 'alone'; document.body.appendChild(el); window.got = []; window.alone = ParsehLLMRow.menu(el, {surface: 'ask', lang: 'fa', onPrompt: c => window.got.push(c && c.name)}); }); await t.settle();
  await t.choose('#alone select', added.id);
  t.eq(await t.see(() => [window.alone.id(), window.alone.prompt().kind, window.got, document.querySelectorAll('#alone .llmrow-copy').length]), [added.id, 'added', ['ZZ added'], 0], 'or for the menu alone, with no button to copy');
});

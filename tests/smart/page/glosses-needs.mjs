// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT A PAIR NEEDS TO BE GLOSSED AS WELL AS IT WAS MEASURED (lib/glossladder.js), with nothing installed: its card says how it
   is glossed now, what the measure was made with, and what one press would get -- by name, and what is chosen elsewhere
   with the way there.  Scene: scenes/glosses-needs.py. */
import { page } from '../stage.mjs';
import { contrast } from './dictionary-kit.mjs';

const CARD = '[data-gl-pair="fa-en"]', flat = async (t, sel) => ((await t.text(sel)) || '').replace(/\s+/g, ' ').trim();
for (const dark of [false, true]) for (const width of dark ? [1280] : [1280, 390])
  page(`needs: nothing installed, ${width} px${dark ? ', dark' : ''}`, {scene: 'glosses-needs', open: true, dark, storage: dark ? {parseh_theme: 'dark'} : {}}, async t => {
    if (width !== 1280) await t.resize(width, 844);
    const fa = t.notes.fa, card = await flat(t, CARD), runs = await flat(t, CARD + ' [data-gl-runs]'), miss = await flat(t, CARD + ' [data-gl-missing]');
    t.eq(await t.count(CARD + ' [data-gl-complete]'), 0, 'it is not said that all is here'); t.lacks(card, 'Everything this pair needs is installed', 'in any words');
    t.eq(await t.attr(CARD + ' [data-gl-runs]', 'data-gl-runs'), 'none', 'now: nothing glosses it');
    t.has(runs, /^Nothing is installed for this pair yet: without a dictionary Parseh glosses nothing\./, 'and it says so');
    t.has(runs, 'The quality measured with two translators reading the whole sentence: ' + fa.said, 'the measure is Parseh\'s own for the pair, to the word');
    t.lacks(card, /\b(old|new|joint) line\b/, 'no name of Parseh\'s own for its ways');
    if (fa.reachable) t.lacks(miss, 'translator', 'the translators can be got, so none is said to be wanting');
    else t.has(miss, /the measure was made with \d translators that run on this computer, and only/, 'translators that cannot be got are said to be wanting');
    t.has(miss, /word analyzer/i, 'the analyzer is named'); t.eq(await t.attr(CARD + ' [data-gl-missing] a', 'href'), '/settings/analysis/', 'with the way to its own page');
    t.ok(await contrast(t, CARD + ' [data-gl-missing] a') >= 4.5, 'which can be read', await contrast(t, CARD + ' [data-gl-missing] a'));
    t.has((await t.texts(CARD + ' .gl-step')).find(x => /LaBSE/.test(x)) || 'no step', /Second sentence model[^]*after the dictionary/, 'the second sentence model is a step of its own, after the dictionary');
    t.has((await t.texts(CARD + ' .gl-step')).find(x => /^Translators:/.test(x.trim())) || 'no step', /quickmt and NLLB-200[^]*Both are used, each checking the other: not one or the other/, 'the two translators are one step, and not a choice');
    await t.press(CARD + ' [data-gl-all]');
    const total = await flat(t, CARD + ' .gl-total');
    t.has(total, /^This gets a dictionary/, 'the button, pressed, says first what it would get: a dictionary');
    t.eq([/the sentence model/.test(total), /sentences people translated/.test(total)], [fa.parts.includes('sentence'), fa.parts.includes('corpus')], 'the sentence model and the translated sentences where the measure had them');
    t.has(total, /the second sentence model \(LaBSE\) \(\d/, 'the second model, with its size');
    t.eq(fa.fetch.filter(n => !total.includes(n)), [], 'each translator by its name'); t.lacks(total, /analyzer|Mozilla/, 'and not the page\'s own translator, nor the analyzer');
    await t.press(CARD + ' [data-gl-notnow]');
    t.eq([await t.count(CARD + ' [data-gl-all]:not([data-gl-go])'), await t.count(CARD + ' .gl-total')], [1, 0], '"Not now": as it was');
    t.eq(t.wrote(/\/(getdict|getcorpus|getmodel|getown|sentence-model\/get)$/).length, 0, 'and nothing was got');
    t.ok(await t.sideways() <= 0, 'nothing is wider than the window', await t.sideways());
  });

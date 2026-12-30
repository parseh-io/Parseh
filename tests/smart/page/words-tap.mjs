// SPDX-License-Identifier: GPL-3.0-or-later
/* A WORD TAPPED IN A SENTENCE (lib/words.js openCloud, compoundOf): the compound it stands in comes first, with both its
   words lit and the word alone under it; a word that is only grammar says so; on a device, from the pack alone.  Which
   compounds a pack holds, and what a word is in its sentence: tests/test_words_compound*.py, test_words_function_words.py. */
import { page } from '../stage.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-tap/' + scene, form, open: true});
const SENT = '#study-stage [data-wd-sentence]', CLOUD = '[data-wd-cloud]', CALL = 'تماس گرفتن', THINK = 'فکر کردن', MI = 'می\u200cکنم';
/* the n-th word written so, pressed by the form's own finger or mouse, or by the keyboard */
const tap = async (t, w, {n = 0, key = false} = {}) => {
  if (!await t.see(([s, w, n]) => { document.querySelectorAll('[data-here]').forEach(x => x.removeAttribute('data-here'));
    const e = [...document.querySelectorAll(s + ' .wd-w')].filter(x => x.textContent === w)[n]; if (e) e.setAttribute('data-here', ''); return !!e; }, [SENT, w, n])) throw Error('no word ' + w + ' in the sentence');
  if (key) { await t.see(() => document.querySelector('[data-here]').focus()); await t.key('Enter'); } else await t.press('[data-here]');
  return cloud(t);
};
const cloud = t => t.see(s => {
  const c = document.querySelector(s), all = q => [...c.querySelectorAll(q)].map(x => x.textContent.replace(/\s+/g, ' ').trim()), r = c.getBoundingClientRect();
  return {first: all(':scope > [data-wd-entry] .wd-cloud-word'), alone: all('[data-wd-cloud-alone] .wd-cloud-word'), also: all('[data-wd-cloud-also] .wd-cloud-word'), label: all('.wd-cloud-label'),
    means: all(':scope > [data-wd-entry] .wd-cloud-means li').join('; '), here: all('[data-wd-cloud-here]'), elsewhere: all('[data-wd-cloud-elsewhere] li').join('; '), role: all('[data-wd-cloud-role]').join(),
    one: all('[data-wd-cloud-one]').join(), noown: all('[data-wd-cloud-noown]').join(), closed: !!c.querySelector('[data-wd-cloud-closed]'), text: c.innerText,
    lit: [...document.querySelectorAll('#study-stage .wd-w[aria-expanded="true"], #study-stage .wd-w.wd-cpd-on')].map(x => x.textContent), inside: r.left >= 0 && r.right <= document.documentElement.clientWidth + .5};
}, CLOUD);
const marked = t => t.see(s => [...document.querySelectorAll(s + ' [data-wd-compound]')].map(x => [x.textContent, x.getAttribute('data-wd-compound')]), SENT);
const answer = async t => {
  if (await t.count('#study-stage .ex-option[data-correct="1"]')) await t.press('#study-stage .ex-option[data-correct="1"]');
  else if (await t.shown('#btn-show')) return await t.press('#btn-show');
  else if (await t.count('#study-stage .ex-typed-input')) await t.fill('#study-stage .ex-typed-input', (await t.see(() => ParsehWords.study.current())).answer || 'x');
  else { await t.press('#study-stage .ex-blank'); await t.press('#study-stage .ex-cloud .ex-cloud-pick'); }
  await t.press('#btn-check');
};

for (const [scene, form, wide, key] of [['a compound', 'desk'], ['a compound', 'desk', 700, true], ['a compound', 'mobile'], ['a compound', 'mobile', 320],
  ['app/a compound', 'phone'], ['app/a compound', 'phone-sideways'], ['app/a compound', 'tablet'], ['app/a compound', 'split'], ['app/a compound', 'tablet-sideways']]) {
  const app = scene.startsWith('app/'), n = form + (wide ? ' ' + wide : '') + (key ? ', by the keyboard' : '') + ': ';
  page('tap: a compound, ' + n.slice(0, -2), at(scene, form), async t => {
    if (wide) await t.resize(wide, 640);
    t.eq(await marked(t), [['تماس', CALL], ['گرفتم', CALL]], n + 'both words of the compound are marked');
    for (const phase of app ? ['before'] : ['before', 'after']) {
      if (phase === 'after') await answer(t);
      for (const [w, alone] of [['تماس', 'تماس'], ['گرفتم', 'گرفتن']]) {
        const c = await tap(t, w, {key}), m = `${n}${phase} the answer, ${w}: `;
        t.eq([c.first, c.label[0], c.alone], [[CALL], 'The word alone', [alone]], m + 'the compound first, then "The word alone"');
        t.has(c.means, 'call', m + 'with what the compound means');
        t.eq(c.lit, ['تماس', 'گرفتم'], m + 'both words are lit');
        t.lacks(c.text, 'اندازه', m + 'and no other compound of the verb');
        t.eq(c.inside, true, m + 'the cloud is inside the screen');
        if (app) {
          t.has(c.text, 'From the practice pack on this device.', m + 'it says that it is the device\'s own');
          await t.bring('[data-wd-cloud] [data-wd-cloud-add]');
          const b = await t.box('[data-wd-cloud] [data-wd-cloud-add]');
          t.ok(b.top >= 0 && b.bottom <= b.H + .5, m + 'Add to my words… can be reached', b);
          await t.back();
          t.eq([await t.count(CLOUD), await t.see(() => location.pathname)], [0, '/words/fa-en/study'], m + 'Android\'s back closes it, and the exercise stays');
        } else await t.key('Escape');
      }
      if (phase === 'before') {
        await t.press(SENT + ' .seg-colour');
        t.eq((await cloud(t)).closed, true, n + 'the word asked says that it opens after the answer');
        await t.key('Escape');
      }
    }
    if (form === 'desk' && !wide) {
      await tap(t, 'تماس');
      await t.press('[data-wd-cloud] [data-wd-cloud-add]');
      t.has((await t.texts('.wd-sheet')).join(' ') + await t.see(() => [...document.querySelectorAll('.wd-sheet input')].map(x => x.value).join(' ')), CALL, 'Add to my words… is for the compound, not for the word alone');
    }
  });
}

page('tap: two compounds, and the same one twice', at('two compounds'), async t => {
  t.eq(await marked(t), [['فکر', THINK], [MI, THINK], ['تماس', CALL], ['گرفت', CALL]], 'every word of the two compounds is marked, می‌کنم as one');
  for (const w of [MI, 'فکر']) {
    const c = await tap(t, w);
    t.eq([c.first, c.lit], [[THINK], ['فکر', MI]], w + ' opens فکر کردن, its two words lit');
    await t.key('Escape');
  }
  t.eq((await tap(t, 'گرفت')).first, [CALL], 'and گرفت opens the other, تماس گرفتن');
});
page('tap: a compound joined by a non-joiner', at('the non-joiner'), async t => {
  t.eq(await marked(t), [['فکر', THINK], [MI, THINK]], 'فکر می‌کنم: both words are marked');
  t.eq((await tap(t, MI)).first, [THINK], 'می‌کنم opens فکر کردن');
});
page('tap: the same compound twice in a sentence', at('twice'), async t => {
  t.eq((await marked(t)).map(x => x[0]), ['تماس', 'گرفت', 'تماس', 'گرفت'], 'all four words are marked');
  t.eq((await tap(t, 'گرفت', {n: 1})).first, [CALL], 'the second گرفت opens it');
  t.eq(await t.see(s => { const all = [...document.querySelectorAll(s + ' .wd-w')], lit = all.filter(x => x.matches('[aria-expanded="true"], .wd-cpd-on')); return [lit.map(x => x.textContent), all.indexOf(lit[0]) > all.findIndex(x => x.textContent === 'گرفت')]; }, SENT), [['تماس', 'گرفت'], true], 'and its own two words are lit, not the first two');
});

page('tap: a compound the pack does not know', at('no row', 'mobile'), async t => {
  t.eq(await marked(t), [], 'nothing is marked');
  const c = await tap(t, 'تماس');
  t.eq([c.first, c.also], [['تماس'], [CALL]], 'the word alone comes first, the compound under it');
  t.has(c.label.join(' | '), /Also, with\s*گرفتم\s*:/, 'which says with what word it is made');
});
page('tap: a compound the pack does not know, on a device', at('app/no row', 'phone'), async t => {
  const c = await tap(t, 'تماس');
  t.eq([c.first, c.also, c.alone], [['تماس'], [], []], 'with no dictionary on the device: the word alone');
});

for (const [p, w, first, lit] of [['fa-en', 'گرفتم', CALL, ['تماس', 'گرفتم']], ['de-en', 'an', 'anrufen', ['rufe', 'an']]])
  page('tap: a sentence of your own, ' + p, at('own ' + p), async t => {
    await answer(t);
    const c = await tap(t, w);
    t.eq([c.first, c.lit], [[first], lit], `${p}: ${w} opens ${first} through the dictionary, its words lit`);
  });

/* ---------------- a word that is grammar */
for (const [app, form] of [['', 'desk'], ['', 'mobile'], ['app/', 'phone'], ['app/', 'phone-sideways'], ['app/', 'tablet']]) {
  page('tap: a preposition, ' + form, at(app + 'a preposition', form), async t => {
    if (!app) await answer(t);
    const c = await tap(t, 'در');
    t.eq(c.here.length, 1, form + ': one meaning is said to be the word\'s here');
    t.has(c.here[0], /\bin\b/, form + ': در is "in" here');
    t.has(c.elsewhere, 'door', form + ': "door" is what it means elsewhere');
    t.has(c.role, 'a preposition', form + ': it is a preposition here');
    t.eq(c.inside, true, form + ': the cloud is inside the screen');
    if (!app) t.has(c.label.join(' | '), 'Elsewhere it also means', form + ': the others stand under a title of their own');
    else { await t.back(); t.eq([await t.count(CLOUD), await t.see(() => location.pathname)], [0, '/words/fa-en/study'], form + ': Android\'s back closes it, and the exercise stays'); }
  });
  page('tap: a particle, ' + form, at(app + 'a particle', form), async t => {
    if (!app) await answer(t);
    const c = await tap(t, 'را');
    t.has(c.noown, 'no translation of its own', form + ': را says that it has no translation of its own');
    t.has(c.noown, 'a particle', form + ': and that it is a particle');
    t.eq(c.inside, true, form + ': its cloud is inside the screen');
  });
  page('tap: a verb whose prefix is written apart, ' + form, at(app + 'a prefix apart', form), async t => {
    for (const phase of app ? ['before'] : ['before', 'after']) {
      if (phase === 'after') await answer(t);
      for (const w of ['می', 'دانم']) {
        const c = await tap(t, w), m = `${form}, ${phase} the answer, ${w}: `;
        t.eq([c.first[0], c.lit], ['دانستن', ['می', 'دانم']], m + 'the verb first, both parts lit');
        t.has(c.one, 'می دانم', m + 'the two are said to be one form');
        t.lacks(c.text.split('The word alone')[0], 'wine', m + 'and never "wine" first');
        await t.key('Escape');
      }
    }
  });
}
page('tap: the pair\'s page says what the pack was built with', at('the pair\'s page'), async t => {
  t.has(await t.text('[data-wd-analyzer-note]'), 'built with the word analyzer', 'the pack was built with the word analyzer');
});

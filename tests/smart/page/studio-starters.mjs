// SPDX-License-Identifier: GPL-3.0-or-later
/* THE PICTURES AND THE RECORDING THE STARTERS SHOW, from a new document to a saved one, a copy deleted, another put in its
   place (editor.js preview, Images…, Recordings…; app.js freshMedia).  Which file is copied and when: fn/studio-starters.py.
   Scenes: scenes/studio-starters.py. */
import { Buffer } from 'node:buffer';
import { page } from '../stage.mjs';

const HOUSE = 'images/starter-house.svg', APPLE = 'images/starter-apple.svg', CHIME = 'audio/starter-chime.mp3', CAT = 'images/cat.png';
// every picture and player of the sheet: where it stands, what it asks for, whether it came and has a size
const media = async t => {
  await t.see(() => { for (const i of document.querySelectorAll('#sheet img')) i.loading = 'eager'; });
  await t.settle();
  return t.see(() => [...document.querySelectorAll('#sheet img, #sheet audio')].map(e => {
    const w = e.closest('.ex-card-image, .ex-card-audio, .ex-image, .ex-audio, figure'), r = (e.closest('.ex-card-audio') || e).getBoundingClientRect(), img = e.tagName === 'IMG';
    return {at: w ? w.tagName === 'FIGURE' ? 'figure' : w.className.split(' ')[0] : '', src: new URL(e.src).pathname, came: img ? e.naturalWidth > 0 : !e.error && e.readyState >= 1,
      seconds: img ? null : e.duration, sized: img || e.controls ? r.width > 20 && r.height > 20 : true}; }));
};
const ALL = [['figure', APPLE], ['figure', CHIME], ['ex-card-image', HOUSE], ['ex-card-audio', CHIME], ['ex-image', APPLE], ['ex-audio', CHIME]];
const places = list => list.map(m => [m.at, m.src]);
const came = list => list.map(m => [m.src, m.came]);
const held = (doc, ps = ALL.map(x => x[1])) => ps.map(p => [`/studio/media/${doc}/${p}`, true]);
// (the preview is drawn again once the writing has paused)
const add = async (t, words, from = '') => { await t.fill('#src', from + words); await t.move(1500); };
const source = t => t.see(() => document.querySelector('#src').value);
const toast = t => t.text('#toast');
const inUse = (t, row, name) => t.see(([row, name]) => [...document.querySelectorAll(row)].map(c => [c.querySelector(name).textContent.split(' ')[0], !!c.querySelector('.ref')]), [row, name]);
// the ✕ of one file, in Images… or Recordings…, with what is asked first
const drop = async (t, door, row, name, close) => {
  const asked = [], heard = d => { asked.push(d.message()); d.accept(); };
  t.page.on('dialog', heard);
  await t.press(door);
  await t.see(([row, name]) => { [...document.querySelectorAll(row)].find(r => r.textContent.includes(name)).querySelector('.del').id = 'drop-it'; }, [row, name]);
  await t.press('#drop-it');
  await close();
  t.page.off('dialog', heard);
  return asked;
};
const images = (t, name) => drop(t, '#btn-images', '.modal .imgcell', name, () => t.press('.modal [data-x=close]'));
const recordings = (t, name) => drop(t, '#btn-audios', '.audio-modal [data-x=mine] .audrow', name, () => t.key('Escape'));
const bytes = (t, path) => t.see(p => fetch(p).then(r => r.ok ? r.text() : r.status), path);

page('a new document, in every language', {scene: 'studio/starters: a new document'}, async t => {
  const wrong = {};
  for (const code of t.notes.languages) {
    await t.open('/studio/new?target=' + code);
    const got = await media(t);
    if (got.length < 3 || got.some(m => !m.src.startsWith('/studio/starter-media/') || !m.came || !m.sized)) wrong[code] = got;
  }
  t.eq([t.notes.languages.length > 10, wrong], [true, {}], 'the pictures and the recording of its starter are all there');
});
page('a document not saved yet, then saved', {scene: 'studio/starters: a new document', open: true, refusals: [/images\/cat\.png/]}, async t => {
  await add(t, t.notes.media, '---\ntitle: Starter media\nlang: en\ntarget: fa\n---\n');
  const got = await media(t);
  t.eq(places(got), ALL.map(([at, p]) => [at, '/studio/starter-media/' + p]), 'wherever a picture or a recording may stand, a starter\'s is shown: on a line, on a card, in an exercise');
  t.all(got, m => m.came && m.sized, 'each has come and is drawn at a size');
  t.all(got.filter(m => m.seconds !== null), m => Math.abs(m.seconds - 1.5) < 0.2, 'the recording is the chime, a second and a half long');
  t.eq(await t.see(() => [...document.querySelectorAll('#sheet .img-placeholder')].filter(e => e.textContent.includes('images/cat.png')).length), 1, 'a picture of one\'s own that is not there yet has its place kept');
  t.eq(await t.see(() => { const e = document.querySelector('#sheet figure.img:not(.audio) img'); e.scrollIntoView({block: 'center'}); const r = e.getBoundingClientRect(); return [r.width > 100, document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2) === e]; }), [true, true], 'the apple can be seen, with nothing over it');
  for (const [door, what, box] of [['#btn-images', 'images', '.modal .imggrid'], ['#btn-audios', 'recordings', '.audio-modal']]) {
    await t.press(door);
    t.eq([await toast(t), await t.count(box)], [`Save the document first — ${what} are stored in its folder`, 0], `the document's ${what} wait for it to be saved`);
  }
  await t.press('#btn-save');
  const doc = await t.see(() => (location.pathname.match(/\/doc\/([a-z0-9-]+)\/edit$/) || [])[1]);
  t.ok(doc, 'saved, it has a page of its own');
  const own = await media(t);
  t.eq(came(own).filter(m => !m[0].endsWith(CAT)), held(doc), 'and shows its own copies');
  t.eq(came(own).filter(m => m[0].endsWith(CAT)), [[`/studio/media/${doc}/${CAT}`, false]], 'the picture it does not hold is missing still');
  await t.press('#btn-images');
  t.eq(await inUse(t, '.modal .imgcell', '.nm'), [['starter-apple.svg', true], ['starter-house.svg', true]], 'Images… lists them as its own, in use');
  await t.press('.modal [data-x=close]');
  await t.press('#btn-audios');
  t.eq(await inUse(t, '.audio-modal [data-x=mine] .audrow', '.audname'), [['starter-chime.mp3', true]], 'and Recordings… the chime');
  await t.open('/studio/doc/' + doc);
  const there = (await media(t)).filter(m => !m.src.endsWith(CAT));
  t.eq([came(there), there.filter(m => !m.sized)], [held(doc), []], 'its page shows them from the document');
});
page('a saved document that names one later', {scene: 'studio/starters: a document that names none', open: true}, async t => {
  await add(t, '\n![a house](images/starter-house.svg)\n', await source(t));
  t.eq(came(await media(t)), [['/studio/starter-media/' + HOUSE, true]], 'the preview shows it at once');
  await t.press('#btn-save');
  t.eq(await toast(t), 'Saved', 'the document is saved');
  await add(t, '\n', await source(t));
  t.eq(came(await media(t)), held(t.notes.doc, [HOUSE]), 'and from then on the document\'s own copy is shown');
});
page('a copy deleted, another put in its place', {scene: 'studio/starters: a document that names them', open: true, refusals: [/\/media\//]}, async t => {
  const doc = t.notes.doc, at = p => `/studio/media/${doc}/${p}`, state = [APPLE, CHIME, HOUSE, CHIME, APPLE, CHIME].map(p => [at(p), p === HOUSE]);
  const now = async () => came(await media(t)).filter(m => !m[0].endsWith(CAT));
  t.eq(await now(), held(doc), 'the document shows its copies');
  t.eq(await images(t, 'starter-apple.svg'), ['“starter-apple.svg” is used by the document — the embed will break. Delete anyway?'], 'a picture in use is deleted only after a warning');
  await recordings(t, 'starter-chime.mp3');
  t.eq(await now(), state, 'the editor shows the two as missing at once');
  await add(t, '\nOne line more.\n', await source(t));
  await t.press('#btn-save');
  t.eq([await toast(t), await now()], ['Saved', state], 'a save does not bring them back');
  await t.reload();
  t.eq(await now(), state, 'nor does opening the editor again');
  // another picture under the name of the house
  const middle = () => t.see(() => { const c = document.createElement('canvas'); c.width = c.height = 20; const g = c.getContext('2d'); g.drawImage(document.querySelector('#sheet img.ex-card-image'), 0, 0, 20, 20); return [...g.getImageData(10, 10, 1, 1).data]; });
  const GREEN = [46, 139, 87, 255], pear = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10" fill="#2e8b57"/></svg>';
  const house = await middle();
  t.ok(house[3] > 0 && JSON.stringify(house) !== JSON.stringify(GREEN), 'the card shows the house', house);
  await images(t, 'starter-house.svg');
  t.eq((await now())[2], [at(HOUSE), false], 'deleted, it is missing at once');
  await t.page.setInputFiles('#img-upload', {name: 'starter-house.svg', mimeType: 'image/svg+xml', buffer: Buffer.from(pear)});
  await t.settle();
  t.eq(await toast(t), 'Uploaded starter-house.svg', 'a picture of one\'s own takes the name');
  await t.move(1500);
  await media(t);
  t.eq(await middle(), GREEN, 'and is what the card shows, not the one of before');
  await t.press('#btn-save');
  t.eq([await toast(t), await bytes(t, at(HOUSE))], ['Saved', pear], 'a save leaves it');
  await t.open('/studio/doc/' + doc);
  const last = await now();
  t.eq([last.filter(m => m[0] === at(HOUSE)).map(m => m[1]), last.filter(m => m[0] !== at(HOUSE))], [[true, true], state.filter(m => m[0] !== at(HOUSE))], 'the document\'s page shows it too, the apple and the chime missing');
});

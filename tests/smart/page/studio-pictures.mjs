// SPDX-License-Identifier: GPL-3.0-or-later
/* A WebP, A GIF AND A HEIC, put into a document (static/editor.js) and into a deck's card (static/exform.js), and shown there.
   How each is kept, and refused: tests/test_picture_formats.py.  Scenes: scenes/studio-pictures.py. */
import { page } from '../stage.mjs';
import { Buffer } from 'node:buffer';

const source = t => t.see(() => document.querySelector('#src').value);
const file = (t, kind, name, mimeType) => ({name, mimeType, buffer: Buffer.from(t.notes.made[kind], 'base64')});
const end = t => t.see(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); });
const toast = t => t.text('#toast');
// what the server keeps under an address: its kind and its bytes
const kept = (t, path) => t.see(async path => { const r = await fetch(path); let s = ''; for (const c of new Uint8Array(await r.arrayBuffer())) s += String.fromCharCode(c); return [r.headers.get('content-type'), btoa(s)]; }, path);
const JPEG = /^\/9j\//;                                       // the first bytes of a JPEG, in base64

page('pictures put into a document', {scene: 'studio/pictures: a document in the editor', open: true, refusals: [/\/images\?name=old/]}, async t => {
  const media = `/studio/media/${t.notes.doc}/images/`;
  t.eq(await t.see(() => ['image/webp', 'image/gif', 'image/heic', '.heic'].filter(k => !document.querySelector('#img-upload').accept.split(',').includes(k))), [], 'the Image button offers WebP, GIF and HEIC');
  t.eq(await t.attr('label[for="img-upload"]', 'for'), 'img-upload', 'and is the button of the chooser');
  const pick = async (...a) => {
    await end(t);
    let chooser = null;
    t.page.once('filechooser', c => { chooser = c; });
    await t.press('label[for="img-upload"]');
    await chooser.setFiles(file(t, ...a));
    await t.settle();
  };
  // the picture of the preview by that name, at its own size
  const drawn = name => t.see(n => { const i = [...document.querySelectorAll('#sheet img')].find(i => i.src.endsWith('/images/' + n)); return i && [i.naturalWidth, i.naturalHeight]; }, name);
  await pick('webp', 'Band.webp', 'image/webp');
  await pick('gif', 'Moving.gif', 'image/gif');
  await pick('heic', 'IMG_0042.HEIC', '');                    // a browser often gives a HEIC no kind at all: its name is enough
  t.has(await toast(t), 'Uploaded img_0042.jpg', 'a HEIC is said to be there as a JPEG');
  await t.move(2000);
  t.has(await source(t), /\n!\[[^\n]*\]\(images\/band\.webp\)\n[^]*\n!\[[^\n]*\]\(images\/moving\.gif\)\n[^]*\n!\[[^\n]*\]\(images\/img_0042\.jpg\)$/, 'each is put in on a line of its own, where the cursor was');
  t.eq([await kept(t, media + 'band.webp'), await kept(t, media + 'moving.gif')], [['image/webp', t.notes.made.webp], ['image/gif', t.notes.made.gif]], 'the WebP and the GIF are kept byte for byte, both its frames');
  const jpeg = await kept(t, media + 'img_0042.jpg');
  t.ok(jpeg[0] === 'image/jpeg' && JPEG.test(jpeg[1]), 'the HEIC is kept as a JPEG', jpeg.map(x => x.slice(0, 40)));
  t.eq((await t.get(`/studio/api/docs/${t.notes.doc}/images`)).images.map(i => i.name).sort(), ['band.webp', 'img_0042.jpg', 'moving.gif'], 'and not beside itself');
  t.eq([await drawn('band.webp'), await drawn('moving.gif'), await drawn('img_0042.jpg')], [[40, 20], [30, 30], [20, 40]], 'the preview shows the three, the photograph upright as the phone held it');
  await end(t);
  await t.see(b => { const d = new DataTransfer(); d.items.add(new File([Uint8Array.from(atob(b), c => c.charCodeAt(0))], 'Dropped.heic', {type: ''})); document.querySelector('.editor-pane').dispatchEvent(new DragEvent('drop', {dataTransfer: d, bubbles: true, cancelable: true})); }, t.notes.made.heic);
  await t.settle();
  t.has(await source(t), '](images/dropped.jpg)', 'a HEIC dropped on the editor goes in the same way');
  const was = await source(t);
  await pick('bmp', 'old.bmp', 'image/bmp');
  t.eq([/only PNG, JPEG, WebP, GIF, HEIC, SVG and PDF pictures can be added/.test(await toast(t)), await source(t)], [true, was], 'a BMP is refused in words that name what can be added, and nothing goes in');
});

page('pictures on the front of a deck\'s cards', {scene: 'studio/pictures: a deck', open: true}, async t => {
  const FORM = '.ex-form-modal';
  // the field of the form that is called so, given an id
  const field = async (label, box) => { await t.see(([label, box]) => { const was = document.querySelector('#the-field'); if (was) was.removeAttribute('id');
    [...document.querySelectorAll('.ex-form-modal label.ex-author-field')].find(l => l.querySelector(':scope > span').textContent === label).querySelector(box).id = 'the-field'; }, [label, box]); return '#the-field'; };
  const text = 'input:not([type=file]),textarea', card = async (word, ...picture) => {
    await t.press('#btn-add-exercise');
    await t.see(() => { [...document.querySelectorAll('.ex-type')].find(e => e.textContent.includes('Embedded vocabulary flashcard')).id = 'the-kind'; });
    await t.press('#the-kind');
    await t.fill(await field('Word or expression', text), word);
    await t.fill(await field('Meaning', text), 'a picture');
    let chooser = null;
    t.page.once('filechooser', c => { chooser = c; });
    await t.press(await field('Front image path', '.ex-upload-row button'));
    await chooser.setFiles(file(t, ...picture));
    await t.settle();
    const path = await t.see(s => document.querySelector(s).value, await field('Front image path', text));
    await t.press(FORM + ' [data-x="save"]');
    return [path, await t.count(FORM)];
  };
  t.eq(await card('آبی', 'webp', 'Sky.webp', 'image/webp'), ['images/sky.webp', 0], 'a WebP uploaded: the field names the deck\'s own copy, and the card is saved');
  t.eq(await card('سرخ', 'heic', 'IMG_9.HEIC', ''), ['images/img_9.jpg', 0], 'a HEIC: the copy is a JPEG');
  const media = `/exercises/media/${t.notes.deck}/`, jpeg = await kept(t, media + 'images/img_9.jpg');
  t.eq(await kept(t, media + 'images/sky.webp'), ['image/webp', t.notes.made.webp], 'the deck serves the WebP as it came, byte for byte');
  t.ok(jpeg[0] === 'image/jpeg' && JPEG.test(jpeg[1]), 'and the photograph as a JPEG', jpeg.map(x => x.slice(0, 40)));
  const items = (await t.get('/exercises/api/decks/' + t.notes.deck)).items;
  t.eq([items.length, items.flatMap(i => i.warnings || [])], [2, []], 'the two cards are in the deck, with nothing to warn of');
  await t.reload();
  for (const n of [1, 2]) await t.press(`.dk-row:nth-child(${n} of .dk-row) .dk-row-toggle`);
  t.eq(await t.see(() => [...document.images].filter(i => i.src.includes('/exercises/media/')).map(i => [i.src.split('/').pop(), i.naturalWidth, i.naturalHeight]).sort()), [['img_9.jpg', 20, 40], ['sky.webp', 40, 20]], 'and each opened in the list of the deck shows its picture');
});

// SPDX-License-Identifier: GPL-3.0-or-later
/* THE RECORDINGS OF A DECK, WRITTEN AND KEPT (static/exform.js, deckroutes.py): sent from a card's form, named by the card,
   given back whole and in part, and carried by the deck's file to another deck.  Heard: journey/exercises-recordings.mjs.
   Scenes: scenes/exercises-desk.py. */
import { Buffer } from 'node:buffer';
import { page } from '../stage.mjs';

const at = (scene, more) => ({scene: 'exercises/desk: ' + scene, open: true, ...more});
const toast = t => t.text('#toast');
/* a recording: silence of its own length, as a WAV */
const wav = n => { const b = Buffer.alloc(44 + n); b.write('RIFF', 0); b.writeUInt32LE(36 + n, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(8000, 24); b.writeUInt32LE(8000, 28); b.writeUInt16LE(1, 32); b.writeUInt16LE(8, 34); b.write('data', 36); b.writeUInt32LE(n, 40); b.fill(128, 44); return b; };
const field = (t, label, sel = 'textarea, input[type=text]') => t.see(([label, sel]) => { const f = [...document.querySelectorAll('.ex-form-modal .ex-author-field')].find(l => (l.querySelector(':scope > span') || {}).textContent === label).querySelector(sel);
  f.id = f.id || 'the-' + (label + sel).replace(/\W/g, ''); return '#' + f.id; }, [label, sel]);
const value = (t, sel) => t.see(s => document.querySelector(s).value, sel);
const add = async (t, kind) => { await t.press('#btn-add-exercise'); await t.press(await t.see(k => { const b = [...document.querySelectorAll('.ex-type')].find(b => b.textContent.includes(k)); b.id = 'the-kind'; return '#the-kind'; }, kind)); };

page('recordings sent from the form, kept, and carried to another deck', at('an empty deck', {refusals: [/\/audio\?/, /api\/import/]}), async t => {
  let handed;
  t.page.on('filechooser', c => c.setFiles(handed));
  const send = async (button, name, data) => { handed = {name, mimeType: 'audio/wav', buffer: data}; await t.press(button); await t.settle(); };
  const deck = t.notes.deck, media = name => `/exercises/media/${deck}/audio/${name}`;
  await add(t, 'Embedded vocabulary flashcard');
  await t.fill(await field(t, 'Word or expression'), '[سلام]{tl}'); await t.fill(await field(t, 'Meaning'), 'hello');
  const front = await field(t, 'Front recording path'), back = await field(t, 'Back recording path');
  await send(await field(t, 'Front recording path', '.ex-upload'), 'Salam.wav', wav(400));
  t.eq([await value(t, front), t.wrote(/\/audio\?/)[0].path], ['audio/salam.wav', `/exercises/api/decks/${deck}/audio?name=Salam.wav`], 'a recording goes to the deck, and its field names it');
  await send(await field(t, 'Back recording path', '.ex-upload'), 'Hello.wav', wav(800));
  t.eq(await value(t, back), 'audio/hello.wav', 'and so does the back\'s');
  await send(await field(t, 'Back recording path', '.ex-upload'), 'notes.mp3', Buffer.from('only text, however it is named'));
  t.eq([await toast(t), await value(t, back)], ['Could not upload the recording: only MP3, M4A, AAC, Ogg, Opus, WAV, FLAC and WebM recordings can be added', 'audio/hello.wav'], 'a file that is no recording is refused, whatever its name, and the field keeps its own');
  await t.press('.ex-form-modal [data-x="save"]');
  t.eq(await toast(t), 'Added to “An empty deck”', 'the card is added with nothing missing');
  await add(t, 'Embedded Jolly flashcard');
  const jolly = await field(t, 'Front — primary text');
  await t.fill(jolly, '[خداحافظ]{tl}');
  await send(await field(t, 'Front — primary text', '.ex-insert-audio'), 'Goodbye.wav', wav(1200));
  t.eq(await value(t, jolly), '[خداحافظ]{tl}\n![](audio/goodbye.wav)', 'Recording… puts it on a line of its own in a jolly card');
  await t.fill(await field(t, 'Back — primary text'), 'goodbye');
  await t.press('.ex-form-modal [data-x="save"]');
  const items = (await t.get('/exercises/api/decks/' + deck)).items;
  t.all([[0, '\nfront-audio: audio/salam.wav\n'], [0, '\nback-audio: audio/hello.wav\n'], [1, '\n  ![](audio/goodbye.wav)\n']], ([i, line]) => items[i].markdown.includes(line), 'the two cards name their recordings');
  const get = (u, range) => t.see(async ([u, range]) => { const r = await fetch(u, range ? {headers: {Range: range}} : {}); return [r.status, r.headers.get('content-type'), r.headers.get('content-range'), btoa(String.fromCharCode(...new Uint8Array(await r.arrayBuffer())))]; }, [u, range]);
  const sizes = {'salam.wav': 400, 'hello.wav': 800, 'goodbye.wav': 1200};
  for (const [name, n] of Object.entries(sizes)) { const g = await get(media(name)); t.ok(g[0] === 200 && /^audio\//.test(g[1]) && g[3] === wav(n).toString('base64'), name + ' is given back as it was sent', g.slice(0, 3)); }
  const part = await get(media('hello.wav'), 'bytes=20-59');
  t.eq([part[0], part[2], part[3]], [206, 'bytes 20-59/844', wav(800).subarray(20, 60).toString('base64')], 'and a part of one when a part is asked for');
  // the deck's file, and back in as another deck
  const zip = Buffer.from(await t.see(async u => { const b = new Uint8Array(await (await fetch(u)).arrayBuffer()); return btoa(String.fromCharCode(...b)); }, `/exercises/api/decks/${deck}/export?scheduling=1`), 'base64');
  await t.open('/exercises/');
  await t.page.setInputFiles('#file-import', {name: 'recordings.zip', mimeType: 'application/zip', buffer: zip}); await t.settle();
  const answer = async words => t.press(await t.see(w => { const b = [...document.querySelectorAll('.dk-modal button')].find(b => b.textContent === w); b.id = 'answered-' + w.replace(/\W/g, ''); return '#' + b.id; }, words));
  await t.press('.dk-modal input[type=checkbox]'); await answer('Import'); await answer('Import as a copy');
  t.eq(await toast(t), 'Imported “An empty deck (copy)”: 2 exercises, all new', 'the deck\'s file is imported as a copy');
  const copy = (await t.get('/exercises/api/decks')).decks.find(d => d.name === 'An empty deck (copy)').path;
  for (const [name, n] of Object.entries(sizes)) t.eq((await get(`/exercises/media/${copy}/audio/${name}`))[3], wav(n).toString('base64'), 'the copy has ' + name + ' of its own');
  await t.open(`/exercises/deck/${copy}/study`);
  t.eq(await t.attr('#study-stage .ex-card-front .ex-card-audio audio', 'src'), `/exercises/media/${copy}/audio/salam.wav`, 'and its card plays that one');
});

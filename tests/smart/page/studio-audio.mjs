// SPDX-License-Identifier: GPL-3.0-or-later
/* RECORDINGS IN THE STUDIO (static/editor.js, app.js, exform.js; serve.py's clip tray): put into a document, picked from
   Recordings…, brought in from the tray, laid out with a stretch, put on a card.  Scenes: scenes/studio-audio.py; what the
   server keeps: fn/studio-audio.py; heard: journey/studio-audio.mjs.  Here a player makes no sound: it says what it was
   asked to play, and stands where the test puts it. */
import { page } from '../stage.mjs';
import { Buffer } from 'node:buffer';

const at = (scene, more) => ({scene: 'studio/audio: ' + scene, open: true, ...more});
const KINDS = 'MP3, M4A, AAC, Ogg, Opus, WAV, FLAC and WebM';
const LINE = n => `![didascalia](audio/${n})`;
const ROOT = new URL('../../..', import.meta.url).pathname, SWATCH = Deno.readFileSync(ROOT + 'tests/fixtures/studio/audio/images/swatch.png');
// a WAV of so many seconds; another level, another file
const wav = (seconds, level = 1) => { const n = 16000 * seconds, b = Buffer.alloc(44 + n, Buffer.from([level, 0])); b.write('RIFF'); b.writeUInt32LE(36 + n, 4); b.write('WAVEfmt ', 8);
  [[16, 16], [1, 20, 2], [1, 22, 2], [8000, 24], [16000, 28], [2, 32, 2], [16, 34, 2]].forEach(([v, i, k]) => k ? b.writeUInt16LE(v, i) : b.writeUInt32LE(v, i)); b.write('data', 36); b.writeUInt32LE(n, 40); return b; };
const file = (name, buffer, mimeType = 'audio/wav') => ({name, mimeType, buffer});
const text = t => t.see(() => document.querySelector('#src').value);
const toast = t => t.text('#toast');
const quiet = t => t.see(() => { document.querySelector('#toast').textContent = ''; });
const end = t => t.see(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); });
const picked = t => t.see(() => { const s = document.querySelector('#src'); return [s.value.slice(s.selectionStart, s.selectionEnd), s.value.lastIndexOf('didascalia') === s.selectionStart]; });
const has = async (t, name) => (await t.get(`/studio/api/docs/${t.notes.doc}/audio`)).audio.some(a => a.name === name);
const tray = async t => (await t.get('/clips/api/list')).clips.map(c => c.name);
// the players of what is drawn there: their recording, and its length in seconds once it has come
const players = (t, sel = '#sheet figure.audio audio') => t.see(s => [...document.querySelectorAll(s)].map(a => [a.getAttribute('src').replace(/^.*\/audio\//, ''), a.readyState >= 1 ? Math.round(a.duration * 10) / 10 : 'not loaded']), sel);
const silent = t => t.see(() => { const P = HTMLMediaElement.prototype; window.__played = [];
  Object.defineProperty(P, 'paused', {configurable: true, get() { return !this.__on; }});
  P.play = function () { window.__played.push(this.getAttribute('src').replace(/^.*\/(audio|media)\//, '')); if (!this.__on) { this.__on = true; this.dispatchEvent(new Event('play')); } return Promise.resolve(); };
  P.pause = function () { if (this.__on) { this.__on = false; this.dispatchEvent(new Event('pause')); } }; });
const played = t => t.see(() => window.__played.splice(0));
// the preview is drawn again a third of a second after the text has changed
const preview = async t => { await t.move(400); await t.settle(); };
const asks = t => { const said = []; t.page.on('dialog', d => { said.push(d.message()); return d.accept(); }); return said; };
// a button, or a field of the exercise form, by its words
const called = async (t, sel, words) => '#' + await t.see(([sel, words]) => { const b = [...document.querySelectorAll(sel)].find(b => b.textContent.includes(words)); return b.id || (b.id = 'b-' + Array.from(words, c => c.codePointAt(0)).join('')); }, [sel, words]);
const field = async (t, label) => '#' + await t.see(label => { const f = [...document.querySelectorAll('.ex-form-modal .ex-author-field')].find(x => x.querySelector(':scope > span')?.textContent === label); return f.id || (f.id = 'f-' + label.replace(/\W/g, '')); }, label);
const menu = async t => { if (!await t.count('details.dropdown[open]:has(#btn-exercise)')) await t.press('details.dropdown:has(#btn-exercise) > summary'); await t.press('#btn-exercise'); };
const form = async (t, type) => { await end(t); await menu(t); await t.press(await called(t, '.ex-type', type)); };

/* ---------------- put into the text */
page('a recording put in with Audio', at('an editor, nothing recorded'), async t => {
  t.eq(await t.see(() => { const i = document.querySelector('#audio-upload'); return [i.accept, i.multiple, document.querySelector('label[for="audio-upload"]').title.startsWith('Upload a recording (' + i.dataset.formats + ') into'), i.dataset.formats]; }),
    ['audio/*,.mp3,.m4a,.aac,.ogg,.oga,.opus,.wav,.flac,.webm', true, true, KINDS], 'Audio offers the recordings the studio takes, and says which');
  const was = await text(t);
  await end(t);
  t.eq(await t.see(() => AUDIO_ACCEPT), await t.attr('#audio-upload', 'accept'), 'the exercise form takes the same kinds of recording as the editor');
  await t.page.setInputFiles('#audio-upload', file('Tone.wav', wav(4)));
  await t.settle();
  t.eq([(await text(t)).slice(was.length).replace(/^\n+/, ''), /\n\n$/.test((await text(t)).split(LINE('tone.wav'))[0])], [LINE('tone.wav'), true], 'its line goes in at the cursor, on a line of its own');
  t.eq([await picked(t), await toast(t)], [['didascalia', true], 'Uploaded tone.wav'], 'its caption is ready to be written over, and it is said');
  await preview(t);
  t.eq([await players(t), await t.attr('#sheet figure.audio audio', 'src')], [[['tone.wav', 4]], `/studio/media/${t.notes.doc}/audio/tone.wav`], 'the preview has its player, with the recording in it');
  t.eq(await t.see(() => { const a = document.querySelector('#sheet figure.audio audio').getBoundingClientRect(), f = document.querySelector('#sheet figure.audio').getBoundingClientRect(); return [a.width > 100, a.left >= f.left - 1, a.right <= f.right + 1]; }), [true, true, true], 'as wide as its figure');
  const one = await text(t);
  await end(t);
  await t.page.setInputFiles('#audio-upload', [file('first.wav', wav(1, 3)), file('second.wav', wav(2, 5))]);
  await t.settle();
  t.eq((await text(t)).slice(one.length), `\n\n${LINE('first.wav')}\n\n${LINE('second.wav')}`, 'two chosen at once go in one after the other');
  await preview(t);
  t.eq([await picked(t), await players(t)], [['didascalia', true], [['tone.wav', 4], ['first.wav', 1], ['second.wav', 2]]], 'the last one\'s caption is ready, and both have their players');
});
const drop = async (t, sel, files) => { const kept = await t.see(([sel, files]) => { const dt = new DataTransfer(), el = document.querySelector(sel);
  for (const f of files) dt.items.add(new File([Uint8Array.from(atob(f.data), c => c.charCodeAt(0))], f.name, {type: f.type}));
  return ['dragover', 'drop'].map(e => !el.dispatchEvent(new DragEvent(e, {bubbles: true, cancelable: true, dataTransfer: dt}))); }, [sel, files.map(f => ({name: f.name, type: f.mimeType, data: f.buffer.toString('base64')}))]); await t.settle(); return kept; };
page('files dropped on the editor', at('an editor, nothing recorded'), async t => {
  const was = (await text(t)).trimEnd(), here = await t.see(() => location.href), added = async () => (await text(t)).slice(was.length).replace(/^\n+/, '');
  await end(t);
  t.eq(await drop(t, '#src', [file('dropped.wav', wav(1))]), [true, true], 'a recording dropped on the text is taken by the page, not opened by the browser');
  t.eq([await added(), await has(t, 'dropped.wav')], [LINE('dropped.wav'), true], 'and goes in as one chosen does');
  await quiet(t);
  t.eq([await drop(t, '#src', [file('notes.txt', Buffer.from('not media'), 'text/plain')]), await toast(t)],
    [[true, true], `notes.txt: only pictures (PNG, JPEG, WebP, GIF, HEIC, SVG, PDF) and recordings (${KINDS}) go into a document`], 'a text dropped there is not opened either, and it is said what goes in');
  t.eq([await drop(t, '#sheet', [file('elsewhere.wav', wav(1, 3))]), await has(t, 'elsewhere.wav')], [[true, true], false], 'a file dropped on the preview does nothing');
  t.eq([await added(), await t.see(() => location.href)], [LINE('dropped.wav'), here], 'neither changes the text, and the editor stays');
  await end(t);
  await drop(t, '#src', [file('third.wav', wav(2, 5)), file('swatch.png', Buffer.from(SWATCH), 'image/png')]);
  t.eq(await added(), [LINE('dropped.wav'), LINE('third.wav'), '![didascalia](images/swatch.png)'].join('\n\n'), 'a recording and a picture dropped together go in in their order');
  await preview(t);
  t.eq([await players(t), await t.see(() => document.querySelector('#sheet figure.img img[src*="/images/swatch.png"]').naturalWidth > 0)], [[['dropped.wav', 1], ['third.wav', 2]], true], 'and both are drawn');
});

/* ---------------- Recordings… */
const rows = t => t.see(() => [...document.querySelectorAll('.audio-modal [data-x="mine"] .audrow')].map(r => [r.dataset.name, r.querySelector('.audsize').textContent, r.querySelector('.ref')?.textContent || '']));
const clips = t => t.see(() => document.querySelector('.audclips').hidden ? [] : [...document.querySelectorAll('.audclips .audrow.clip')].map(r => [r.querySelector('.audtext').textContent, [...r.querySelectorAll('button')].map(b => b.textContent).join(' ')]));
const inside = t => t.see(() => !!document.activeElement.closest('.audio-modal'));
const mark = (t, name) => t.see(n => { const b = document.querySelector(`.audio-modal .audrow[data-name="${n}"] .audplay`); return [b.textContent, b.classList.contains('playing')]; }, name);
page('Recordings…: what the document has', at('an editor, two recordings and the tray', {refusals: [/audio\/tone\.wav/]}), async t => {
  const asked = asks(t);
  await silent(t);
  await t.press('#btn-audios');
  t.eq([await rows(t), await inside(t)], [[['spare.wav', '47 kB', ''], ['tone.wav', '63 kB', 'in use']], true], 'it lists the document\'s recordings and which are in use, and has the keys');
  await t.press('.audrow[data-name="tone.wav"] .audplay');
  t.eq([await played(t), await mark(t, 'tone.wav'), await t.count('.audio-modal')], [['tone.wav'], ['❚❚', true], 1], '▶ plays that recording, and the window stays');
  await t.press('.audrow[data-name="spare.wav"] .audplay');
  t.eq([await played(t), await mark(t, 'tone.wav'), await mark(t, 'spare.wav')], [['spare.wav'], ['▶', false], ['❚❚', true]], 'another ▶ plays the other in its place');
  await t.press('.audrow[data-name="spare.wav"] .audplay');
  t.eq([await played(t), await mark(t, 'spare.wav')], [[], ['▶', false]], 'and a second press stops it');
  await t.press('.audrow[data-name="spare.wav"] .del');
  t.eq([asked.splice(0), (await rows(t)).map(r => r[0]), await has(t, 'spare.wav'), await has(t, 'tone.wav')], [['Delete “spare.wav”?'], ['tone.wav'], false, true], '✕ asks, and deletes that file alone');
  t.eq(await inside(t), true, 'the keys stay in the window when the row goes');
  await t.key('Escape');
  t.eq([await t.count('.audio-modal'), await t.see(() => document.activeElement.id)], [0, 'btn-audios'], 'Escape shuts it, and the keys are back on its button');
  await t.key('Enter');
  t.eq([await t.count('.audio-modal'), await inside(t)], [1, true], 'opened from the keyboard it has the keys too');
  await t.press('.audrow[data-name="tone.wav"] .audname');
  const n = async () => (await text(t)).split('audio/tone.wav').length - 1;
  t.eq([await n(), await t.count('.audio-modal')], [2, 0], 'a press on a recording puts it in at the cursor and shuts the window');
  await t.press('#btn-undo');
  t.eq(await n(), 1, '↺ takes it out again');
  await t.press('#btn-audios');
  await t.press('.audrow[data-name="tone.wav"] .del');
  t.eq([asked, await t.text('.audio-modal [data-x="mine"]')], [['“tone.wav” is used by the document — the embed will break. Delete anyway?'], 'No recordings uploaded yet — use the Audio button, or drag an MP3, M4A, Ogg, WAV or other recording into the editor.'],
    'one that is in use says so before it goes, and an empty list says how to fill it');
});
page('Recordings…: the clips in the tray', at('an editor, two recordings and the tray', {refusals: [/clips\/api\/hello/]}), async t => {
  const asked = asks(t), {hello, bye, ciao} = t.notes, row = c => `.audclips .audrow[data-name="${c.name}"]`;
  await silent(t);
  await end(t);
  await t.press('#btn-audios');
  t.eq(await clips(t), [['خداحافظ', '▶ Add ✕'], ['سلام', '▶ Add ✕']], 'the clips cut from books and videos in the document\'s language are listed, newest first, with ▶, Add and ✕');
  t.eq(await t.text(row(hello) + ' small'), `${hello.name} · 3.0 s · A Persian reader`, 'each says how long it is and where it was cut');
  await t.press(row(hello) + ' .audplay');
  t.eq(await played(t), [hello.name], '▶ plays the clip from the tray');
  await t.press(row(hello) + ' [data-x="add"]');
  t.has(await text(t), `\n\n![سلام](${hello.path})`, 'Add puts its line in, its words the caption');
  t.eq([await t.count('.audio-modal'), await has(t, hello.name), await toast(t)], [0, true, 'Brought 1 file from the clip tray'], 'and a copy into the document, which is said');
  t.eq((await players(t)).at(-1), [hello.name, 3], 'the preview has its player at once, before anything is saved');
  await t.press('#btn-audios');
  await t.press(row(bye) + ' .del');
  t.eq(asked, [`Delete “${bye.name}” from the clip tray? A document, a deck or a card it already went into keeps its own copy.`], '✕ asks first');
  t.eq([await clips(t), await inside(t), (await tray(t)).sort()], [[['سلام', '▶ Add ✕']], true, [hello.name, ciao.name].sort()], 'then that clip alone leaves the tray, and the window stays with the keys in it');
  await t.see(id => fetch(`/clips/api/${id}`, {method: 'DELETE'}).then(r => r.status), hello.name);
  await t.press(row(hello) + ' .del');
  t.eq([await clips(t), await t.shown('.audclips'), await has(t, hello.name)], [[], false, true], 'one that was gone already goes without a word, and the document keeps its copy');
});
page('a clip that was added too late', at('an editor, two recordings and the tray'), async t => {
  await t.press('#btn-audios');
  await t.later('another page has emptied the tray');
  await t.press(`.audclips .audrow[data-name="${t.notes.hello.name}"] [data-x="add"]`);
  t.eq(await toast(t), t.notes.hello.name + ' is no longer in the clip tray', 'a clip another page took away is said to be gone');
});
page('Recordings… with no tray to ask', at('an editor, two recordings and the tray'), async t => {
  // the studio run on its own has no tray: nothing answers at /clips/
  const lost = t.holdAnswer(/GET \/clips\//, {lose: 'before'});
  await t.press('#btn-audios');
  t.eq([(await rows(t)).length, await t.shown('.audclips')], [2, false], 'the document\'s own are listed, and of clips nothing is said');
  await lost.go();
});
const PASTE = {allow: ['clipboard-read', 'clipboard-write']};
const paste = async (t, words) => { await t.see(w => navigator.clipboard.writeText(w), words); await t.key('Control+V'); };
page('a text that names a clip, pasted', {...at('an editor, two recordings and the tray'), ...PASTE}, async t => {
  const {bye} = t.notes;
  await end(t);
  await paste(t, `\n\n![goodbye](${bye.path})\n`);
  t.has(await text(t), `![goodbye](${bye.path})`, 'the words are in the text');
  t.eq([await has(t, bye.name), await toast(t), (await tray(t)).includes(bye.name)], [true, 'Brought 1 file from the clip tray', true], 'the clip is brought into the document, which is said, and the tray keeps it');
  t.eq((await players(t)).at(-1), [bye.name, 3], 'and the preview has its player');
});

/* ---------------- a stretch of a recording */
const T = k => `.imgpanel [data-t="${k}"]`;
const put = async (t, k, v) => { await t.press(T(k)); await t.key('Control+A'); await t.page.keyboard.insertText(v); await t.key('Tab'); };
page('a stretch set in the layout panel', at('an editor, two recordings and the tray'), async t => {
  await t.press('#sheet figure.audio figcaption');
  t.eq([await t.text('.imgpanel .panel-head span'), await t.shown('.imgpanel .times-row')], ['Recording layout', true], 'the caption opens the recording\'s layout, with its stretch');
  t.eq(await t.see(() => [...document.querySelectorAll('.imgpanel .times input')].map(x => x.title)), ['Start time — seconds or m:ss, to the hundredth; empty = from the beginning', 'End time — seconds or m:ss, to the hundredth; empty = to the end'], 'which says that it takes hundredths');
  await put(t, 'start', 'abc');
  t.eq([await toast(t), await t.see(s => document.querySelector(s).value, T('start')), /start=/.test(await text(t))], ['Time as seconds or m:ss, to the hundredth (e.g. 65.25 or 1:05.25)', '', false], 'what is no time is refused, and not written');
  await put(t, 'start', '1.2');
  await put(t, 'end', '0:02.05');
  t.has(await text(t), /!\[didascalia\]\(audio\/tone\.wav\)\{[^}]*start=1\.2 end=2\.05\}/, 'the stretch is written in the text');
  t.eq([await t.see(s => document.querySelector(s).value, T('end')), await toast(t), await t.attr('#sheet figure.audio audio', 'src')], ['0:02.05', 'Recording layout saved in the markdown', `/studio/media/${t.notes.doc}/audio/tone.wav#t=1.2,2.05`], 'the panel shows it as it was meant, says that it is kept, and the player follows');
  await t.key('Escape');
  t.eq(await t.shown('.imgpanel'), false, 'Escape shuts the panel');
});
// the i-th player put at a second of its recording, and told to play; where it is then, and whether it plays
const from = (t, i, second) => t.see(([i, second]) => { const a = document.querySelectorAll('#sheet figure.audio audio')[i]; if (!a.__set) { a.__set = true; Object.defineProperty(a, 'currentTime', {get() { return this.__at || 0; }, set(v) { this.__at = v; }}); } a.pause(); a.__at = second; a.play(); return [a.currentTime, !a.paused]; }, [i, second]);
const goes = async (t, i, second) => { await t.see(([i, s]) => { document.querySelectorAll('#sheet figure.audio audio')[i].__at = s; }, [i, second]); await t.move(300); return t.see(i => { const a = document.querySelectorAll('#sheet figure.audio audio')[i]; return [a.currentTime, !a.paused]; }, i); };
page('a stretch played on the page', at('a page with a stretch'), async t => {
  await silent(t);
  t.eq(await t.see(() => { const f = document.querySelector('#sheet figure.audio'); return [f.dataset.start, f.dataset.end, f.dataset.idx, document.querySelector('#dl-zip').textContent]; }), ['1.2', '2.05', '0', 'Markdown + media (.zip)'], 'the page has the stretch, and its download is named for what it carries');
  t.eq([await from(t, 0, 0), await from(t, 0, 2.05), await from(t, 0, 3.5), await from(t, 0, 1.6)], [[1.2, true], [1.2, true], [1.2, true], [1.6, true]], 'played from outside its stretch it starts at the start; from inside, where it was left');
  t.eq([await goes(t, 0, 1.9), await goes(t, 0, 0.3), await goes(t, 0, 2.04)], [[1.9, true], [1.2, true], [2.04, false]], 'it plays on inside it, comes back when it is dragged before it, and stops at its end');
  t.eq([await from(t, 1, 0), await from(t, 1, 4)], [[0, false], [4, false]], 'a stretch that begins after the recording has ended stops at once');
  t.eq([await from(t, 2, 0), await goes(t, 2, 3.9)], [[2, true], [3.9, true]], 'and one with no end plays to the end of the recording');
});
page('a stretch that begins after the end, its length not known yet', at('a page with a stretch'), async t => {
  await silent(t);
  t.eq(await t.see(() => { const a = document.querySelectorAll('#sheet figure.audio audio')[1]; Object.defineProperty(a, 'duration', {configurable: true, get: () => NaN}); a.play(); const was = !a.paused; delete a.duration; a.dispatchEvent(new Event('seeked')); return [was, !a.paused]; }), [true, false],
    'it stops as soon as its length is known, and does not look for its start for ever');
});
page('the recording\'s layout on the page', at('a page with a stretch'), async t => {
  await t.over('#sheet figure.audio figcaption');
  t.eq(await t.see(() => { const f = document.querySelector('#sheet figure.audio'), b = f.querySelector('.audio-edit'), r = b.getBoundingClientRect(), a = f.querySelector('audio').getBoundingClientRect(); return [getComputedStyle(b).opacity, r.top >= a.bottom - 3, r.right <= f.getBoundingClientRect().right + 1]; }), ['1', true, true], 'its ⚙ shows when it is pointed at, under the player and not over its controls');
  await t.press('#sheet figure.audio .audio-edit');
  await put(t, 'end', '3.5');
  t.has((await t.get('/studio/api/docs/' + t.notes.doc)).markdown, /audio\/tone\.wav\)\{[^}]*start=1\.2 end=3\.5\}/, 'and a stretch changed there is saved in the document');
});

/* ---------------- a recording on a card */
page('a recording on a word\'s card', at('an editor, nothing recorded'), async t => {
  await silent(t);
  await form(t, 'Embedded vocabulary flashcard');
  await t.fill(await field(t, 'Word or expression') + ' textarea', '[کتاب]{tl}');
  await t.fill(await field(t, 'Meaning') + ' textarea', 'book');
  const front = await field(t, 'Front recording path');
  await t.press(front + ' .ex-audio-play');
  t.eq([await toast(t), await played(t)], ['No recording named yet', []], '▶ of an empty field says that there is none');
  await t.page.setInputFiles(front + ' input[type=file]', file('word.wav', wav(2, 5)));
  await t.settle();
  t.eq([await t.see(s => document.querySelector(s + ' input:not([type=file])').value, front), await has(t, 'word.wav')], ['audio/word.wav', true], 'Upload keeps the recording in the document and names it in the field');
  t.eq(await players(t, '.ex-form-preview .ex-card-audio[data-side="front"] audio'), [['word.wav', 2]], 'the form\'s card has it');
  await t.press(front + ' .ex-audio-play');
  t.eq([await played(t), await t.text(front + ' .ex-audio-play')], [['word.wav'], '❚❚'], 'the field\'s ▶ plays it');
  await t.press(front + ' .ex-audio-play');
  t.eq([await played(t), await t.text(front + ' .ex-audio-play')], [[], '▶'], 'and stops it');
  await t.see(() => { window.__sides = document.querySelector('.ex-form-preview .ex-flashcard').className; });
  await t.press('.ex-form-preview .ex-card-front .ex-card-play');
  t.eq([await played(t), await t.see(() => document.querySelector('.ex-form-preview .ex-flashcard').className === window.__sides)], [['word.wav'], true], 'the card\'s own 🔊 plays it, and does not turn the card');
  await t.press('.ex-form-modal [data-x="save"]');
  t.has(await text(t), 'front-audio: audio/word.wav', 'the card goes into the text with its recording');
});
page('a recording in a card of blocks', at('an editor, nothing recorded'), async t => {
  await form(t, 'Embedded Jolly flashcard');
  const front = await field(t, 'Front — primary text');
  await t.fill(front + ' textarea', 'سلام');
  const chosen = new Promise(go => t.page.once('filechooser', c => go(c.setFiles(file('card.wav', wav(1, 7))))));
  await t.press(front + ' .ex-insert-audio');
  await chosen;
  await t.settle();
  t.eq(await t.see(s => document.querySelector(s + ' textarea').value, front), 'سلام\n![](audio/card.wav)', 'Recording… puts its line under the words');
  await t.fill(await field(t, 'Back — primary text') + ' textarea', 'hello');
  t.eq(await players(t, '.ex-form-preview figure.audio audio'), [['card.wav', 1]], 'the form\'s card has its player');
  // the card as the page draws it, not in the window's small grey print
  t.eq(await t.see(() => { const f = document.querySelector('.ex-form-preview .ex-card-front .ex-card-blocks'), a = getComputedStyle(f), b = getComputedStyle(f.querySelector(':scope > p')); return [b.fontSize === a.fontSize, b.color === a.color]; }), [true, true], 'and its words are drawn as on the page');
  await t.press('.ex-form-modal [data-x="save"]');
  t.has(await text(t), 'front-primary: |\n  سلام\n  ![](audio/card.wav)', 'the card is written with its line');
  await preview(t);
  t.eq([await players(t), await has(t, 'card.wav')], [[['card.wav', 1]], true], 'and the preview has it, from the document\'s own file');
});
page('a card copied as Markdown, pasted', {...at('an editor, a card\'s clip in the tray'), ...PASTE}, async t => {
  const {wound, doc} = t.notes, front = `[زخم]{tl}\n![](${wound.path})`, back = '| tense | form |\n|---|---|\n| past | wound |', block = s => '|\n' + s.split('\n').map(x => '  ' + x).join('\n');
  const card = `:::exercise flashcard\ncard-type: jolly\nfront-primary: ${block(front)}\nback-primary: ${block(back)}\nback-secondary: wound the clock\n:::`;
  await end(t);
  await menu(t);
  await t.press('.ex-picker [data-x="paste"]');
  t.eq([await t.see(() => document.activeElement.classList.contains('ex-paste')), await t.shown('.ex-type-grid')], [true, false], 'Paste markdown… gives a box to paste into, in place of the kinds');
  await paste(t, 'copied from a card sheet:\n\n' + card + '\n\nthe end\n');
  await quiet(t);
  await t.press('.ex-picker [data-x="open"]');
  t.eq(await t.see(() => [document.querySelector('.ex-form-modal h3').textContent, document.querySelector('.ex-form-modal [data-x="save"]').textContent, ...[...document.querySelectorAll('.ex-form-modal textarea.ex-jolly-text')].map(x => x.value)]),
    ['Add Embedded Jolly flashcard', 'Insert exercise', front, '', back, 'wound the clock'], 'it opens in the form as a new card, its fields as they were');
  t.eq([await has(t, wound.name), await toast(t)], [true, 'Brought 1 file from the clip tray'], 'its clip has been brought into the document, which is said');
  t.eq([await players(t, '.ex-form-preview figure.audio audio'), await t.attr('.ex-form-preview figure.audio audio', 'src')], [[[wound.name, 2]], `/studio/media/${doc}/${wound.path}`], 'and the form\'s card plays the document\'s copy');
  await t.press('.ex-form-modal [data-x="save"]');
  t.has(await text(t), '\n\n' + card, 'Insert exercise puts it in as it was copied');
  t.eq(/copied from a card sheet|the end/.test(await text(t)), false, 'and none of the words around it');
});
page('a document not saved yet takes no recording', at('a document not saved yet'), async t => {
  const SAVE = /^Save the document first/;
  await t.page.setInputFiles('#audio-upload', file('tone.wav', wav(1)));
  await t.settle();
  t.has(await toast(t), SAVE, 'Audio says to save it first');
  await quiet(t);
  await t.press('#btn-audios');
  t.has(await toast(t), SAVE, 'Recordings… too');
  await quiet(t);
  await form(t, 'Embedded vocabulary flashcard');
  await t.page.setInputFiles(await field(t, 'Back recording path') + ' input[type=file]', file('tone.wav', wav(1)));
  await t.settle();
  t.has(await toast(t), /Save the document first/, 'and so does a card\'s Upload');
  t.eq(t.wrote(/\/audio/).length, 0, 'nothing is sent');
});

/* ---------------- drawn on the page */
for (const [form, narrow] of [['desk', false], ['mobile', true]])
  page(`recordings and a card of blocks on the page, ${form}`, at('a page of recordings and cards', {form}), async t => {
    const p = await t.see(() => { const floor = 18 * parseFloat(getComputedStyle(document.documentElement).fontSize);
      return [...document.querySelectorAll('#sheet figure.audio')].filter(f => !f.closest('.ex-flashcard')).map(f => { const box = f.parentElement, cs = getComputedStyle(box), b = box.getBoundingClientRect(), n = k => parseFloat(cs[k]);
        const left = b.left + n('paddingLeft') + n('borderLeftWidth'), right = b.right - n('paddingRight') - n('borderRightWidth'), r = f.getBoundingClientRect(), a = f.querySelector('audio').getBoundingClientRect();
        return {share: +f.dataset.width, align: f.dataset.align, w: a.width, column: right - left, least: Math.min(floor, right - left), gaps: [r.left - left, right - r.right], in: r.left >= left - 1 && r.right <= right + 1 && a.left >= r.left - 1 && a.right <= r.right + 1}; }); });
    t.eq(p.length, 4, form + ': the page\'s four recordings are there');
    t.all(p, x => x.in && (narrow ? x.w >= x.least - 1 && ({center: Math.abs(x.gaps[0] - x.gaps[1]) <= 2, left: x.gaps[0] <= 1, right: x.gaps[1] <= 1})[x.align] : Math.abs(x.w - x.column * x.share / 100) <= 2),
      form + (narrow ? ': none is so narrow that its player loses the line of its time, and each is on its side' : ': each is as wide as it was written') + ', inside its column');
    t.all(await players(t, '#sheet audio'), x => x[1] > 0, form + ': each has its recording');
    await t.press('.ex-flashcard[data-card-type="jolly"] .ex-card-field.secondary');
    const c = await t.see(() => { const card = document.querySelector('.ex-flashcard[data-card-type="jolly"]'), r = card.getBoundingClientRect(), all = [...card.querySelectorAll('.ex-card-back :is(table, ul, figure, img, .box)')];
      return {turned: card.classList.contains('flipped'), kinds: [...new Set(all.map(e => e.tagName))].sort(), out: all.map(e => [e.tagName, e.getBoundingClientRect()]).filter(([, b]) => b.left < r.left - 1 || b.right > r.right + 1).map(([n]) => n), pictures: [...card.querySelectorAll('.ex-card-back img')].map(i => i.naturalWidth > 0)}; });
    t.eq([c, await t.sideways() <= 0], [{turned: true, kinds: ['DIV', 'FIGURE', 'IMG', 'TABLE', 'UL'], out: [], pictures: [true]}, true], form + ': the card turned holds its table, its list, its box and its picture, and the page does not scroll sideways');
  });

/* ---------------- the tray's own page */
page('the clip tray', at('the clip tray'), async t => {
  const asked = asks(t), {hello, bye, ciao, frame, doc} = t.notes, names = () => t.see(() => [...document.querySelectorAll('.crow')].map(r => r.dataset.name));
  const door = '.hub-browser a.door.wide[href="/clips/"]';
  t.eq(await t.text(door + ' .tag'), '4 clips', 'the first page has a door to it, saying how many clips wait there');
  await t.press(door);
  t.eq([await names(), await t.text('#count')], [[frame, ciao, bye, hello].map(c => c.name), '4 clips in the tray'], 'it lists every clip, newest first, whatever its language, and counts them');
  t.eq([await t.see(() => document.querySelector('.crow img').naturalWidth > 0), await t.texts('.crow .cabt b')], [true, ['a frame', 'ciao', 'خداحافظ', 'سلام']], 'a picture is shown, and each has its words');
  t.eq(await t.see(async () => { const a = [...document.querySelectorAll('.crow audio')]; return Promise.all(a.map(async a => { const ready = new Promise(go => { a.onloadedmetadata = () => go(Math.round(a.duration)); a.onerror = () => go('no recording'); }); a.preload = 'metadata'; a.load(); return ready; })); }), [1, 3, 3], 'and each recording has its player');
  await t.press(`.crow[data-name="${hello.name}"] .del`);
  t.has(asked[0], `Delete “${hello.name}” from the clip tray?`, '✕ asks first');
  t.eq([await names(), await t.text('#count'), (await tray(t)).length, await has(t, hello.name)], [[frame, ciao, bye].map(c => c.name), '3 clips in the tray', 3, true], 'then it is gone from the tray, and the document it went into keeps its copy');
  await t.resize(400, 800);
  t.eq([await t.sideways() <= 0, await t.see(() => [...document.querySelectorAll('.crow')].filter(r => { const b = r.getBoundingClientRect(); return b.left < 0 || b.right > innerWidth + 1; }).length)], [true, 0], 'in a narrow window nothing goes past the edge');
  await t.press('#empty-tray');
  t.has(asked[1], 'Delete all 3 clips in the tray?', 'Empty the tray asks first');
  t.eq([asked.length, await names(), await t.shown('#none'), await t.see(() => document.querySelector('#empty-tray').disabled), await tray(t), await has(t, hello.name)], [2, [], true, true, [], true], 'then every clip is gone, the page says so, and the document has its own still');
  await t.open('/');
  t.eq(await t.text(door + ' .tag'), 'the tray is empty', 'and so does the door');
});

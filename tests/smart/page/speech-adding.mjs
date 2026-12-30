// SPDX-License-Identifier: GPL-3.0-or-later
/* ADDING A VIDEO WITH SPEECH TO TEXT (youtube/lib/addstt.js on /youtube/add/): what is offered and why, a film transcribed into the box, whose the box is, the words of a failure,
   a page left and come back to, a browser that cannot record a tab, and the block in every language.  The review itself: page/speech-review.mjs.  A YouTube tab recorded:
   tests/youtube_capture.mjs.  Scenes: scenes/speech-adding.py, the transcription's own worker on the test's clock. */
import { page } from '../stage.mjs';
import { NO_WAVE, youtube } from '../scenes/books-hands.mjs';
import { faint, said } from '../scenes/speech-hands.mjs';

const PANEL = '0:00\nسلام دنیا\n0:02.5\nخداحافظ\n', MINE = '0:01\nسلام دنیا\n0:05\nخداحافظ\n', HELD = 'a transcription is running — cancel it first';
const NOT_THEIRS = /device_index|float16|int8|compute[ _]capability|CTranslate2|cuDNN|beam|vad/i;       // the program's words, never the person's
const adding = (name, scene, o, fn) => page('adding with speech to text: ' + name, {scene: 'speech-adding/' + scene, open: true, refusals: [NO_WAVE, /transcribe\/(start|status|media)/], ...o}, async t => {
  t.said = [], t.answer = true;                          // what the page asked, and what it is told
  t.page.on('dialog', d => { t.said.push(d.message()); return t.answer ? d.accept() : d.dismiss(); });
  await fn(t);
});
const again = async (t, label) => { if (label) await t.later(label); await t.see(() => { dispatchEvent(new Event('focus')); }); await t.settle(); };          // the page looked at again
const state = t => t.attr('#stt', 'data-state'), box = t => t.see(() => document.querySelector('#transcript').value), value = (t, s) => t.see(s => document.querySelector(s).value, s);
const can = t => t.see(() => [...document.querySelectorAll('#stt button, #stt select, #stt a[href]')].filter(e => e.getClientRects().length && !e.disabled).map(e => e.id || e.tagName));
const options = (t, s) => t.see(s => [...document.querySelectorAll(s + ' option')].map(o => [o.value, o.textContent]), s);
const windowOpen = t => t.see(() => document.querySelector('#stt_workspace').open), toast = t => t.see(() => { const e = document.getElementById('parseh-toast'); return e && e.classList.contains('show') ? e.textContent : ''; });
const film = async (t, n = 0, lang = 'fa') => { await t.fill('#path', t.notes.films[n]); await t.choose('#lang', lang); };
/* a second at a time, until it is so: the lines it said on the way */
const comes = async (t, want, most = 60) => { const lines = []; for (let k = 0; k < most && await state(t) !== want; k++) { await t.move(1000); const s = await said(t, '#stt_say'); if (s && lines.at(-1) !== s) lines.push(s); } t.eq(await state(t), want, 'the block comes to be: ' + want); return lines; };
const use = async t => { const lines = await comes(t, 'review'); if (!await windowOpen(t)) await t.press('#stt_open'); await t.press('#stt_use'); return lines; };

/* ---------------------------------------------------------------- what is offered */
adding('not installed', 'not installed', {}, async t => {
  t.eq([await state(t), await can(t)], ['absent', ['stt_setup']], 'the one thing to press is the way to set it up');
  t.eq(await t.see(() => { const a = document.querySelector('#stt_setup'); return [a.getAttribute('href'), a.target, a.rel]; }), ['/settings/speech/', '_blank', 'noopener'], 'in a tab of its own: the page and what is in it stay');
  t.has(await said(t, '#stt_absent'), /optional.*on this computer.*pasting one works exactly as it always did/i, 'it says what it is, and that it is not needed');
  t.eq([await t.shown('#transcript'), await t.shown('#subedit')], [true, true], 'the box and its editor are there');
  t.eq(t.asked.map(a => a.path).filter(p => /transcribe(?!\/pending)|lookup\/api/.test(p)), ['/lookup/api/speech'], 'the page asked the computer what it has, and nothing else');
  await again(t, 'the program alone');
  t.has(await said(t, '#stt_absent'), 'a model still has to be added', 'the program without a model: said');
  t.eq(await can(t), ['stt_setup'], 'with the same way on');
  await film(t);
  await t.fill('#transcript', MINE);
  await t.press('#empty');
  t.has(await t.see(() => location.pathname), /^\/youtube\/v\/[^/]+\/$/, 'a pasted transcript makes a video as ever');
  t.eq([await t.count('.seg .fa .w') > 0, await t.count('#stt, [id^="stt_"]'), /whisper|speech[- ]to[- ]text|addstt|api\/transcribe/i.test(await t.see(() => document.documentElement.outerHTML + performance.getEntriesByType('resource').map(e => e.name).join()))], [true, 0, false], 'whose player has nothing of speech to text');
});
adding('installed meanwhile in another tab', 'not installed', {}, async t => {
  await t.choose('#lang', 'fa');
  await again(t, 'both models are there');
  t.eq(await state(t), 'idle', 'looked at again, the page offers it: nothing is loaded again');
  await t.later('Whisper knows no Hindi');
  await again(t);
  await t.choose('#lang', 'hi');
  t.eq([await state(t), await can(t), await said(t, '#stt_why')], ['nolang', [], 'Speech to text cannot listen for Hindi. Paste the transcript instead, as always.'], 'a language Whisper does not know: nothing to press, and why');
  await t.choose('#lang', 'fa');
  t.eq(await state(t), 'idle', 'back to one it knows');
});
adding('the models and the processor', 'installed', {}, async t => {
  t.eq(await options(t, '#stt_model'), [['large-v3-turbo', 'faster-whisper / large-v3-turbo — Recommended · faster and lighter'], ['large-v3', 'faster-whisper / large-v3 — Higher accuracy · larger and slower']], 'both models, the lighter first, each with what it is for');
  t.eq([await state(t), await value(t, '#stt_model'), await options(t, '#stt_proc'), await said(t, '#stt_now'), await t.shown('#stt_gpu')],
       ['idle', 'large-v3-turbo', [['auto', 'Automatic — recommended'], ['cpu', 'CPU']], 'Processing: Automatic · currently CPU', false], 'no card: Automatic, which is the processor, and nothing of a card');
  t.eq((await can(t)).filter(x => !['stt_model', 'stt_proc', 'A'].includes(x)), ['stt_go'], 'the one thing to do is Transcribe');
  t.has(await said(t, '#stt_how'), /reads? the film|film named above/i, 'of the film named above');
  t.lacks(await t.text('#stt'), NOT_THEIRS, 'none of the program\'s own words');
  for (const [label, id] of [['the turbo model alone', 'large-v3-turbo'], ['the large model alone', 'large-v3']]) { await again(t, label); t.eq([(await options(t, '#stt_model')).map(o => o[0]), await value(t, '#stt_model')], [[id], id], label + ': it is offered, and chosen'); }
  await t.later('both models are there');
  await again(t, 'a card that is not ready');
  t.eq([(await options(t, '#stt_proc')).map(o => o[0]), await said(t, '#stt_now')], [['auto', 'cpu'], 'Processing: Automatic · currently CPU'], 'a card that is not ready cannot be chosen');
  t.has(await said(t, '#stt_gpu'), /not ready.*CPU transcription still works/, 'and why is said');
  await again(t, 'a card that is ready');
  t.eq([await options(t, '#stt_proc'), await said(t, '#stt_now'), await t.shown('#stt_gpu')], [[['auto', 'Automatic — recommended'], ['cpu', 'CPU'], ['cuda', 'NVIDIA GPU']], 'Processing: Automatic · currently NVIDIA GeForce RTX 4070', false], 'ready, it can, and Automatic is the card');
  await t.choose('#stt_proc', 'cpu');
  t.eq(await said(t, '#stt_now'), 'Processing: CPU', 'the processor chosen');
  await t.choose('#stt_proc', 'cuda');
  t.eq(await said(t, '#stt_now'), 'Processing: NVIDIA GPU · NVIDIA GeForce RTX 4070', 'the card chosen');
  t.lacks(await t.text('#stt'), NOT_THEIRS, 'still none of the program\'s words');
  await t.choose('#stt_model', 'large-v3');
  t.eq((await t.post('/lookup/api/speech', {})).preferences.models_by_language, {fa: 'large-v3'}, 'the model is the computer\'s to remember, for this language');
  await t.reload();
  t.eq([await value(t, '#stt_model'), await value(t, '#stt_proc')], ['large-v3', 'cuda'], 'loaded again, both are as they were chosen');
  await t.later('the turbo model alone');
  await again(t, 'no card');
  t.eq([await value(t, '#stt_model'), await value(t, '#stt_proc')], ['large-v3-turbo', 'auto'], 'and gone, the choice falls to what there is');
});

/* ---------------------------------------------------------------- a film transcribed */
adding('a film into the box', 'installed', {open: '/youtube/add/?src=film&by=llm'}, async t => {
  await film(t);
  await t.press('#stt_go');
  const lines = await comes(t, 'review');
  t.eq([lines.includes('Loading large-v3-turbo…'), lines.some(l => /^Transcribing on CPU… \d+%$/.test(l))], [true, true], 'it says that it loads the model, then how far it is');
  t.eq([await box(t), await windowOpen(t)], ['', true], 'at its end nothing is in the box: it is reviewed first');
  await t.press('#stt_use');
  t.eq([await state(t), await box(t)], ['idle', PANEL], '«Use» puts it there, a time and a caption a line');
  t.eq((await t.post('/youtube/api/transcript', {transcript: PANEL, lang: 'fa'})).captions.map(c => [c.start, c.text]), [[0, 'سلام دنیا'], [2.5, 'خداحافظ']], 'as the page reads it');
  t.eq(t.wrote(/\/api\/(add|empty|local)$/).length, 0, 'no video is added');
  t.has(await said(t, '#stt_note'), /The transcript is in the box: 2 captions.*has not been added/, 'which it says');
  t.has(await said(t, '#stt_tied'), 'made by speech to text (faster-whisper / large-v3-turbo)', 'and whose work the box is');
  t.eq(await t.later('what is left of the sound'), [], 'and nothing of the sound is left behind');
  await t.press('#subedit');
  t.eq(await t.see(() => [...document.querySelectorAll('.se-row')].map(r => [r.querySelector('.se-at').value, r.querySelector('.se-text').value])), [['0:00', 'سلام دنیا'], ['0:02.5', 'خداحافظ']], 'its editor opens on it');
  await t.press('.se-foot .se-use');
  t.eq([await t.count('.se-box'), await box(t)], [0, PANEL], 'and gives the same back');
});
adding('what is held while it runs, and Cancel', 'installed', {open: '/youtube/add/?src=film&by=llm'}, async t => {
  await t.later('it is slow');
  await film(t, 2);
  await t.fill('#transcript', 'my own words');
  await t.press('#stt_go');
  t.eq([t.said.length, /^Replace the transcript in the box with a new one made by speech to text\?/.test(t.said[0])], [1, true], 'over words in the box it asks first');
  await comes(t, 'working');
  t.eq([await t.shown('#stt_go'), await t.shown('#stt_cancel'), await t.see(() => document.querySelector('#stt_workspace').matches(':modal'))], [false, true, true], 'its window is over the page, with Cancel and no second Transcribe');
  const second = await t.post('/youtube/api/transcribe/start', {source: 'film', path: t.notes.films[2], lang: 'fa', model: 'large-v3-turbo', processing: 'cpu'});
  t.eq([second.ok, second.code], [false, 'busy'], 'and the computer takes no second one');
  await t.press('#stt_back');
  t.eq([await windowOpen(t), await state(t), await said(t, '#stt_open'), await t.shown('#stt_go'), await t.shown('#stt_cancel')], [false, 'working', 'Open transcription', false, false], 'back on the page it goes on, with the way to its window');
  await t.press('.path[data-src="yt"]');
  t.eq([await toast(t), await t.shown('#src-film')], [HELD, true], 'the other source answers that it is held');
  await t.move(1600);                                     // (it says so once in a second and a half)
  await t.choose('#lang', 'ar');
  t.eq([await value(t, '#lang'), await toast(t)], ['fa', HELD], 'so does the language');
  await t.move(1600);
  await t.choose('#stt_model', 'large-v3');
  t.eq([await value(t, '#stt_model'), await toast(t)], ['large-v3-turbo', HELD], 'so does the model');
  await t.move(1600);
  await t.press('#path');
  await t.page.keyboard.type('zzz');
  t.eq([await value(t, '#path'), await toast(t)], [t.notes.films[2], HELD], 'and the film');
  await t.choose('#gloss', 'it');
  t.eq(await value(t, '#gloss'), 'it', 'the glosses\' language is nothing of the sound\'s, and is free');
  await t.press('#stt_open');
  await t.press('#stt_cancel');
  await comes(t, 'idle');
  t.eq([await windowOpen(t), await box(t)], [false, 'my own words'], 'cancelled, the window goes and the box is as it was');
  t.eq(await t.later('what is left of the sound'), [], 'nothing of the sound is left');
  t.has(await said(t, '#stt_note'), 'was cancelled. The transcript in the box was not touched.', 'which it says');
  await t.choose('#lang', 'ar');
  t.eq([await value(t, '#lang'), await t.see(() => document.querySelector('#path').readOnly)], ['ar', false], 'all of it is free again');
  await t.press('#stt_go');
  await comes(t, 'working');
  await t.press('#stt_cancel');
  await comes(t, 'idle');
  t.eq(await box(t), 'my own words', 'started and cancelled again: the same');
});
adding('whose words are in the box', 'installed', {open: '/youtube/add/?src=film&by=llm'}, async t => {
  const prompt = async () => [await t.shown('#pshow'), await t.shown('#pinfo')], prepare = async () => { await t.press('#prepare'); await t.move(1500); t.eq(await prompt(), [true, true], 'a prompt is prepared from the box'); };
  const more = async x => { await t.see(() => { const e = document.querySelector('#transcript'); e.focus(); e.setSelectionRange(e.value.length, e.value.length); }); await t.page.keyboard.type(x); await t.settle(); };
  await film(t);
  await t.fill('#transcript', MINE);
  await prepare();
  t.answer = false;
  await t.press('#stt_go');
  t.eq([t.said.length, await state(t), t.wrote(/transcribe\/start/).length, await box(t), await prompt()], [1, 'idle', 0, MINE, [true, true]], 'asked and told no, nothing starts and nothing changes');
  t.answer = true;
  await t.press('#stt_go');
  await use(t);
  t.eq([t.said.length, await box(t), await prompt()], [3, PANEL, [false, false]], 'told yes, it asks again before the words go in; the prompt made of the old ones goes');
  await t.press('#stt_go');
  t.eq(t.said.length, 3, 'over its own work it does not ask');
  await use(t);
  await more('x');
  t.has(await said(t, '#stt_tied'), 'has been edited since', 'a letter typed: it says that the box was edited');
  t.answer = false;
  await t.press('#stt_go');
  t.eq([t.said.length, await state(t)], [4, 'idle'], 'and asks again');
  await t.fill('#transcript', PANEL);
  await t.choose('#stt_proc', 'cpu');
  t.eq([/made by speech to text/.test(await said(t, '#stt_tied')), /edited since/.test(await said(t, '#stt_tied'))], [true, false], 'the same words back, or another processor, and it is its work');
  await prepare();
  await more(' ');
  t.eq(await prompt(), [false, false], 'a key in the box, and a prompt made before goes');
  await t.fill('#transcript', PANEL);
  await prepare();
  await t.press('#path');
  await t.page.keyboard.type('z');
  await t.settle();
  t.eq(await t.shown('#pshow'), false, 'a key in the film\'s name too');
  t.answer = true;
  // what the sound was heard with, changed: the box is nobody's again, and keeps its words
  for (const [what, change, put] of [['language', () => t.choose('#lang', 'ar'), () => t.choose('#lang', 'fa')], ['model', () => t.choose('#stt_model', 'large-v3'), () => t.choose('#stt_model', 'large-v3-turbo')], ['video', () => t.fill('#path', t.notes.films[1]), () => t.fill('#path', t.notes.films[0])], ['video', () => t.press('.path[data-src="yt"]'), () => t.fill('#url', 'aB3dE5fG7hJ')]]) {
    await film(t);
    await t.press('#stt_go');
    await use(t);
    t.eq(await t.shown('#stt_tied'), true, 'transcribed, the box is its work');
    await change();
    t.eq([await t.shown('#stt_tied'), await box(t)], [false, PANEL], `another ${what}: it is not, and the words stay`);
    t.has(await said(t, '#stt_note'), `no longer tied to speech to text: the ${what} changed`, 'which is said');
    await put();
    t.eq([await state(t), await t.shown('#stt_tied')], ['idle', false], 'and the old one back does not make it so again');
  }
});
adding('the box typed into while it runs', 'installed', {}, async t => {
  await film(t);
  await t.press('#stt_go');
  await comes(t, 'working');
  await t.press('#stt_back');
  await t.fill('#transcript', 'typed while it ran');
  await comes(t, 'idle');
  t.eq([await box(t), await t.shown('#stt_use'), t.said], ['typed while it ran', false, []], 'what was typed stays, and nothing is offered over it');
  t.has(await said(t, '#stt_note'), 'stale review was discarded', 'and it says why');
});

/* ---------------------------------------------------------------- when it does not go */
adding('the words of a failure', 'installed', {open: '/youtube/add/?src=film&by=llm'}, async t => {
  const fails = async what => { await t.press('#stt_go'); await comes(t, 'idle'); const note = await said(t, '#stt_note'); t.eq([await box(t), await t.shown('#stt_go'), await t.shown('#stt_cancel')], ['keep me', true, false], what + ': the box and the buttons are as they were'); return note; };
  await film(t);
  await t.fill('#transcript', 'keep me');
  const other = (await t.post('/youtube/api/transcribe/start', {source: 'youtube', url: 'https://www.youtube.com/watch?v=zA1bC2dE3fG', lang: 'fa', model: 'large-v3-turbo', processing: 'cpu'}));
  t.eq(await fails('another one running'), 'Another transcription is running. Wait for it to finish, or stop it from the page that started it.', 'which it says');
  await again(t);
  t.has(await said(t, '#stt_busy'), 'busy right now', 'looked at again, the page says that the computer is busy');
  t.eq(await t.shown('#stt_go'), true, 'and leaves the button: the computer decides');
  await t.post('/youtube/api/transcribe/cancel', {job: other.job});
  await again(t);
  t.eq(await t.shown('#stt_busy'), false, 'over, it says it no more');
  await t.fill('#path', '/nowhere/at/all.mp4');
  t.has(await fails('no such film'), 'no file at /nowhere/at/all.mp4', 'its name is said');
  await film(t);
  await t.later('it hears nothing');
  t.has(await fails('no word in it'), /^[A-Z].{10,}\.$/, 'a sentence says so');
  await t.later('the card fails it');
  await again(t, 'a card that is ready');
  await t.choose('#stt_proc', 'cuda');
  t.eq(await fails('the card, chosen, does not start'), 'CUDA was requested but could not be initialized. Choose Automatic or CPU to use the processor instead.', 'it says so and does nothing behind the person\'s back');
  t.lacks(await t.text('#stt'), /boom|Traceback/, 'without the program\'s own words');
  await t.choose('#stt_proc', 'auto');
  await t.press('#stt_go');
  const lines = await use(t);
  t.eq([lines.some(l => l.startsWith('The graphics card could not start this model, so Parseh continued on the CPU.')), await box(t)], [true, PANEL], 'chosen by Parseh, it goes on without the card and says so');
});
adding('a computer that does not answer', 'installed', {}, async t => {
  await film(t);
  const silent = t.holdAnswer(/POST .*transcribe\/status/, {lose: 'before'});
  await t.press('#stt_go');
  await t.move(3000);
  await silent.go();
  t.eq([await state(t), /has not answered for a moment/.test(await said(t, '#stt_note'))], ['working', true], 'its silence is said, and is no verdict');
  await use(t);
  t.eq([await box(t), /has not answered/.test(await said(t, '#stt_note'))], [PANEL, false], 'answering again, the words come and the silence is forgotten');
  await t.fill('#transcript', '');
  const before = t.wrote(/transcribe\/start/).length, lost = t.holdAnswer(/POST .*transcribe\/result/, {lose: 'before'});
  await t.press('#stt_go');
  for (let k = 0; k < 30 && !lost.seen; k++) await t.move(1000);
  await lost.go();
  t.ok(lost.seen > 0, 'the words were asked for, and did not come');
  await use(t);
  t.eq([await box(t), t.wrote(/transcribe\/start/).length - before], [PANEL, 1], 'they are asked for again, and nothing is heard a second time');
  await t.later('nothing is installed');
  await t.fill('#transcript', '');
  await t.press('#stt_go');
  await t.move(3000);
  t.eq([await state(t), await can(t)], ['absent', ['stt_setup']], 'the program gone meanwhile: the way to set it up again');
});
adding('left and come back to', 'installed', {}, async t => {
  const held = () => t.see(() => document.querySelector('#path').readOnly);
  await film(t);
  await t.press('#stt_go');
  await comes(t, 'working');
  await t.reload();
  await t.move(1500);
  t.eq([await state(t), await value(t, '#lang'), await held()], ['working', 'fa', true], 'loaded again, the page is at the same work');
  await comes(t, 'review');
  t.eq([await windowOpen(t), await said(t, '#stt_open')], [false, 'Resume transcript review'], 'its review waits behind a button');
  await use(t);
  t.eq(await box(t), PANEL, 'and its words go into the box');
  await t.reload();
  t.has(await said(t, '#stt_tied'), 'made by speech to text', 'whose work it is outlives another loading');
  await t.fill('#transcript', '');
  await t.press('#stt_go');
  await comes(t, 'working');
  await t.press('#stt_cancel');
  await comes(t, 'idle');
  await t.reload();
  t.eq([await state(t), await held()], ['idle', false], 'cancelled, nothing is found running');
  await t.see(() => { localStorage.setItem('yt_add_stt_state', JSON.stringify({job: {id: 'AAAAAAAAAAAAAAAA', kind: 'film', key: 'film:/x', lang: 'fa', model: 'large-v3-turbo', hash: ''}})); });
  await t.reload();
  await t.move(3000);
  t.eq([await state(t), await held()], ['idle', false], 'and one the computer has forgotten is let go');
});

/* ---------------------------------------------------------------- a browser that cannot record a tab */
const AGENT = 'only Chrome and Edge, on a computer, can record the sound of a tab';
for (const [name, form, why, init] of [['another browser', 'desk', AGENT, () => { Object.defineProperty(navigator, 'userAgentData', {get: () => undefined}); }],
  ['a page of another device by http', 'desk', 'recording this tab needs the page opened at this computer’s address, or at the https address from another device, in Chrome or Edge', () => { Object.defineProperty(window, 'isSecureContext', {get: () => false}); }],
  ['a phone', 'mobile', AGENT, () => { Object.defineProperty(navigator, 'userAgentData', {get: () => ({brands: [{brand: 'Chromium', version: '1'}], mobile: true})}); }]])
  adding('no tab to record, ' + name, 'installed', {form, open: false}, async t => {
    await t.page.addInitScript(init);
    await youtube(t);
    await t.open('/youtube/add/?src=yt&by=empty');
    t.eq([await state(t), await can(t)], ['notab', []], 'nothing of it can be pressed for a video of YouTube\'s');
    t.eq(await said(t, '#stt_why'), 'Automatic transcription of a YouTube video records this tab’s sound while the video plays, and this browser cannot: ' + why + '. Pasting the transcript works as it always did.', 'and why');
    await t.open('/youtube/add/?src=film&by=empty');
    t.eq(await state(t), 'idle', 'a film needs no recording');
    await t.open('/youtube/add/?src=yt&by=empty');
    await t.fill('#url', 'zB1cD2eF3gH');
    await t.choose('#lang', 'fa');
    await t.fill('#transcript', MINE);
    await t.press('#empty');
    await t.move(1500);
    t.eq(await t.see(() => location.pathname), '/youtube/v/zB1cD2eF3gH/', 'and a pasted transcript makes the video');
  });

adding('the models of each language', 'models of a language', {}, async t => {
  const offered = async code => { await t.choose('#lang', code); return [(await options(t, '#stt_model')).map(o => o[0]).sort(), await value(t, '#stt_model')]; };
  t.eq(await offered('fa'), [['fa-accuracy', 'fa-fast', 'large-v3', 'large-v3-turbo'], 'fa-fast'], 'Persian: its own and those of every language, the one chosen in Settings first');
  await t.choose('#stt_model', 'large-v3');
  t.eq(await offered('hi'), [['hi-accuracy', 'large-v3', 'large-v3-turbo'], 'hi-accuracy'], 'Hindi: its own, not Persian\'s');
  t.eq((await offered('it'))[0], ['it-turbo', 'large-v3', 'large-v3-turbo'], 'Italian: its own');
  t.eq((await offered('fa'))[1], 'large-v3', 'back to Persian, what was chosen here is chosen still');
});

/* ---------------------------------------------------------------- in every language */
const past = t => t.see(() => {
  const W = document.documentElement.clientWidth, H = document.documentElement.clientHeight, s = document.getElementById('stt'), w = document.getElementById('stt_workspace'), bad = [];
  const inside = (box, all, what) => { const r = box.getBoundingClientRect(); for (const e of all) { const b = e.getBoundingClientRect(); if (b.width && (b.left < r.left - 1 || b.right > r.right + 1)) bad.push(`${e.id || e.tagName} is past ${what}`); } if (box.scrollWidth > box.clientWidth + 1) bad.push(what + ' scrolls sideways'); };
  if (document.documentElement.scrollWidth > W + 1) bad.push('the page scrolls sideways');
  inside(s, [...s.querySelectorAll('*')].filter(e => e.getClientRects().length && !e.closest('#stt_workspace')), 'the block');
  if (w.open) { const r = w.getBoundingClientRect(), head = w.querySelector('header'), cols = w.querySelector('.stt-workspace-columns');
    if (r.left < -1 || r.right > W + 1 || r.top < -1 || r.bottom > H + 1) bad.push('the window is past the screen');
    if (head && cols && (getComputedStyle(head).position === 'fixed' || head.getBoundingClientRect().bottom > cols.getBoundingClientRect().top + 1)) bad.push('its head is over its columns');
    inside(w, [...w.querySelectorAll('*')].filter(e => e.getClientRects().length), 'the window'); }
  return bad; });
for (const [form, theme, dir] of [['desk', 'light', 'ltr'], ['mobile', 'light', 'ltr'], ['desk', 'dark', 'rtl'], ['mobile', 'sepia', 'rtl'], ['mobile', 'dark', 'ltr'], ['desk', 'sepia', 'ltr']])
  adding(`every language: ${form}, ${theme}, ${dir}`, 'installed', {form, dark: theme === 'dark', storage: {parseh_theme: theme}, open: '/youtube/add/?src=film&by=llm'}, async t => {
    await t.see(d => { document.documentElement.dir = d; }, dir);
    const codes = Object.keys((await t.post('/lookup/api/speech', {})).languages), bad = [];
    for (const code of codes) {
      await t.choose('#lang', code);
      const [name, native] = await t.see(c => document.querySelector(`#lang option[value="${c}"]`).textContent.split(' — '), code), says = await said(t, '#stt_lang');
      if (!says.includes(name) || !says.includes(native) || await state(t) !== 'idle') bad.push(`${code}: ${says}`);
      bad.push(...(await past(t)).map(x => `${code}: ${x}`));
    }
    t.eq([codes.length >= 11, bad], [true, []], 'each is named, in its own words too, and the block fits');
    t.eq(await faint(t, '#stt .stt-title b, #stt_intro, #stt_now, #stt_lang, #stt_how, #stt label', 4.5), [], 'all of it can be read');
    await t.later('it is slow');
    await film(t, 1, 'ja');
    await t.press('#stt_go');
    await t.move(4000);
    t.eq([await past(t), await t.shown('#stt_bar'), await t.shown('#stt_cancel')], [[], true, true], 'at work it fits too, with a bar and Cancel');
  });

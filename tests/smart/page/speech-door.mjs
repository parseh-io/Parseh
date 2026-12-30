// SPDX-License-Identifier: GPL-3.0-or-later
// SETTINGS → SPEECH TO TEXT: what is here, what each part costs, getting it, stopping, removing, and what the graphics card says.
import { page } from '../stage.mjs';
import { bar, choosing, faint, on, row, said } from '../scenes/speech-hands.mjs';

const at = (name, form = 'desk', more = {}) => ({scene: 'speech/' + name, form, open: true, ...more});
const TURBO = 'large-v3-turbo', LARGE = 'large-v3', LOST = 'The server did not answer.';
const get = id => row(id) + ' [data-get]', stop = id => row(id) + ' [data-stop]', drop = id => row(id) + ' [data-remove]';
const yes = id => row(id) + ' [data-yes]', no = id => row(id) + ' [data-cancel]';
const status = async t => (await t.post('/lookup/api/speech', {full: true})).speech;
const WHO = [['the computer', ''], ['another device', ', another device']];

for (const [who, tail] of WHO) page(`speech to text, nothing installed: ${who}`, at('nothing' + tail), async t => {
  t.eq([await t.text('h1.idx'), await said(t, '.whomay .gate')], ['speech to text', 'any device let in'], 'the page says what it is, and that any device let in may');
  t.has(await said(t, '.whomay'), 'Downloads are checked before use', 'and why that is safe');
  t.eq([await t.count('[data-lock]'), await t.count('#sp button:disabled')], [0, 0], 'no lock and no dead button');
  const rows = await t.see(() => [...document.querySelectorAll('#sp [data-row]')].map(e => [e.dataset.row, e.querySelectorAll('[data-get]').length]).filter(([id]) => id !== 'cpu' && id !== 'gpu'));
  const have = await status(t);
  t.eq(rows.map(r => r[0]).sort(), ['runtime', ...Object.keys(have.models), ...Object.keys(have.aligners).map(c => 'align-' + c)].sort(), 'a row for the program, every model and every language\'s exact word times');
  t.eq(rows.filter(r => r[1] !== 1), [], 'each with one «Get it»');
  t.eq(await t.see(() => [...document.querySelectorAll('#sp [data-get]')].filter(b => !b.getAttribute('aria-label').startsWith(b.textContent + ': ')).length), 0, 'named by the words it shows, then its part');
});

page('speech to text, nothing installed: the words', at('nothing'), async t => {
  t.eq((await t.see(() => [...document.querySelectorAll('#sp h2.part, #sp-second')].filter(e => e.getClientRects().length).map(e => e.id || e.firstChild.textContent.trim()))).slice(0, 3),
    ['Whisper program', 'sp-second', 'Whisper models'], 'the program first, then the second pass, then the models');
  const program = await said(t, row('runtime'));
  for (const words of ['The speech program', 'Not yet', '129 MB', 'if you stop it, it starts again from the beginning']) t.has(program, words, `the program: ${words}`);
  const turbo = await said(t, row(TURBO)), large = await said(t, row(LARGE));
  for (const words of ['faster-whisper / large-v3-turbo', 'Recommended · faster and lighter', '1.8 GB', 'includes the speech program']) t.has(turbo, words, `the usual model: ${words}`);
  for (const words of ['faster-whisper / large-v3', 'Higher accuracy · larger and slower', '3.2 GB']) t.has(large, words, `the larger one: ${words}`);
  const cpu = await said(t, row('cpu'));
  t.has(cpu, 'CPU · ready', 'the processor is ready');
  t.has(cpu, 'Speech to text will work on this computer. A compatible NVIDIA graphics card can make it considerably faster, but one is not required.', 'and needs nothing more');
  t.has(cpu, 'Long videos may take some time', 'and says what it is like');
  t.lacks(cpu, 'CUDA', 'without a word of CUDA');
  t.has(await said(t, row('gpu')), 'No NVIDIA graphics card was found on this computer.', 'the card is looked for by itself, and none is said');
  t.eq(await t.count('details.tech[open]'), 0, 'technical details are folded');
  t.has(await said(t, '#sp-band'), '0 MB', 'nothing is kept yet');
  const chips = await t.see(() => [...document.querySelectorAll('.lang-chip')].map(e => { const n = e.querySelector('.nat'), b = n.getBoundingClientRect(); return [n.lang, n.textContent, getComputedStyle(n).direction, !e.classList.contains('no'), b.left >= 0 && b.right <= innerWidth]; }));
  t.eq(chips.map(c => c[0]).sort(), ['ar', 'ca', 'de', 'en', 'es', 'fa', 'fr', 'hi', 'it', 'ja', 'tr', 'zh'], 'every language of Parseh\'s has its chip');
  t.eq(chips.filter(c => !c[3] || !c[4]), [], 'offered, and inside the screen');
  t.eq(chips.filter(c => c[2] === 'rtl').map(c => c[0]).sort(), ['ar', 'fa'], 'Persian and Arabic from the right');
  t.eq(['فارسی', 'العربية', '日本語', 'हिन्दी'].filter(n => !chips.some(c => c[1] === n)), [], 'each by its own name');
});

for (const [who, tail] of WHO) page(`speech to text, getting it and stopping: ${who}`, at('nothing' + tail), async t => {
  await t.press(get(TURBO));
  await t.move(10000);
  const first = await bar(t, TURBO);
  await t.move(10000);
  t.ok(first >= 8 && await bar(t, TURBO) >= first + 8, 'the bar moves', [first, await bar(t, TURBO)]);
  const busy = await said(t, row(TURBO));
  t.has(busy, 'Downloading', 'it says what it does'); t.has(busy, 'of 1.8 GB', 'and how much');
  t.eq([await t.count(stop(TURBO)), await t.count(get(TURBO))], [1, 0], '«Stop» in place of «Get it»');
  await t.move(90000);
  const here = await said(t, row(TURBO));
  t.has(here, 'Installed', 'it is installed');
  for (const words of ['1.6 GB', 'dropbox-dash/faster-whisper-large-v3-turbo', 'MIT']) t.has(here, words, `and says ${words}`);
  t.has(await said(t, row('runtime')), 'Installed', 'the program came with it');
  t.has(await said(t, row('runtime') + ' .it-lic'), 'BSD-3-Clause', 'with its licence');
  t.has(await said(t, '#sp-band'), 'GB', 'and what is kept is counted');
  await t.press(get(LARGE));
  await t.move(5000);
  await t.press(stop(LARGE));
  await t.move(3000);
  const stopped = await said(t, row(LARGE));
  t.has(stopped, 'You stopped it', 'stopped, it says who stopped it');
  t.has(stopped, 'Start again goes on from there', 'and that nothing is lost');
  t.lacks(stopped, 'The last try stopped', 'which is no failure');
  t.eq(await t.text(get(LARGE)), 'Start again', 'its button starts again');
});

page('speech to text: a download that fails', at('no connection'), async t => {
  await t.press(get('runtime'));
  await t.move(15000);
  const bad = await said(t, row('runtime'));
  t.has(bad, 'Check the connection and press Start again; nothing was installed.', 'the reason is a sentence');
  t.has(bad, 'Did not finish', 'it did not finish');
  t.lacks(await said(t, row('runtime') + ' .st'), 'Stopped', 'which is not «Stopped»');
  t.lacks(bad, 'getstt:', 'and no name of a program is in it');
  t.eq(await t.text(get('runtime')), 'Start again', 'the button the sentence names');
  await t.later('the connection is back');
  await t.press(get('runtime'));
  await t.move(25000);
  t.has(await said(t, row('runtime')), 'Installed', 'and starting again installs it');
});

for (const [who, tail] of WHO) page(`speech to text, removing a model: ${who}`, at('turbo' + tail), async t => {
  const here = await said(t, row(TURBO)), program = await said(t, row('runtime'));
  t.has(here, 'built 28 September 2026', 'it says when it was made');
  t.has(program, 'faster-whisper 1.2.1', 'the program says its version'); t.has(program, 'CTranslate2 4.8.2', 'and its engine\'s');
  await t.press(drop(TURBO));
  t.has(await said(t, row(TURBO)), 'Remove the large-v3-turbo model? It frees 1.6 GB; getting it back is a 1.6 GB download.', 'it asks first, and says what it frees');
  await t.press(no(TURBO));
  t.eq([await t.count(row(TURBO) + ' .ask'), (await status(t)).models[TURBO].have], [0, true], '«Keep it» keeps it');
  await t.press(drop(TURBO));
  await t.press(yes(TURBO));
  await t.move(3000);
  const now = await status(t);
  t.has(await said(t, row(TURBO)), 'Not yet', 'removed, it is not here');
  t.eq([now.models[TURBO].have, now.runtime.state], [false, 'ready'], 'and the program stays');
});

page('speech to text: removing the program', at('large'), async t => {
  await t.press(drop('runtime'));
  t.has(await said(t, row('runtime')), 'The models stay, but cannot be used until the program is back.', 'it says what becomes of the models');
  await t.press(yes('runtime'));
  await t.move(3000);
  t.has(await said(t, row('runtime')), 'Not yet', 'the program is gone');
  t.has(await said(t, row(LARGE)), 'Installed', 'and the model is still here');
});

for (const [state, word, why] of [['older', 'Built by an older Parseh', 'installed by an older Parseh'], ['newer', 'Built by a newer Parseh', 'installed by a newer Parseh'],
  ['other_python', 'Built for another Python', 'installed for python 3.11'], ['broken', 'Incomplete', 'incomplete']])
  page(`speech to text: a program that is ${state}`, at(state), async t => {
    const s = await said(t, row('runtime'));
    t.has(s, word, 'it says so'); t.has(s.toLowerCase(), why.toLowerCase(), 'and why');
    t.eq(await t.texts(get('runtime')), ['Install it again'], 'with one button, which mends it');
    t.has(await said(t, row(TURBO)), 'Installed', 'the model is a model still');
    await t.press(get('runtime'));
    await t.move(8000);
    const now = await said(t, row('runtime'));
    t.has(now, 'Installed', 'pressed, it is made again'); t.lacks(now, word, 'and is no more what it was');
  });

page('speech to text: a computer that cannot run it', at('old, and no Python for it'), async t => {
  const s = await said(t, row('runtime')), cpu = await said(t, row('cpu')), modes = await said(t, '.modes');
  t.has(s, 'Not available', 'the program says so'); t.has(s, 'built for Python 3.12 only', 'and why');
  t.eq(await t.count('#sp [data-get]'), 0, 'no button that could not work');
  t.has(cpu, 'CPU · not usable here', 'the processor says it too'); t.has(cpu, 'built for Python 3.12 only', 'with the same reason');
  t.lacks(cpu, 'will work', 'and promises nothing');
  t.has(modes, 'Not usable on this computer', 'nor does «Processing»'); t.lacks(modes, 'Works on every computer', 'which says no more that it works everywhere');
});

page('speech to text: a program that is here and cannot run', at('here, and no Python for it'), async t => {
  t.has(await said(t, row('runtime')), 'Not available', 'it says so');
  t.eq([await t.count(get('runtime')), await t.count(drop('runtime'))], [0, 1], 'nothing to get, and it can be removed');
  await t.press(drop('runtime'));
  t.ok(/It frees \d+ MB/.test(await said(t, row('runtime'))), 'with how much room that gives back', await said(t, row('runtime')));
  await t.press(yes('runtime'));
  await t.move(3000);
  t.eq((await status(t)).runtime.have, false, 'and it is gone');
});

page('speech to text: a computer with no build of it', at('no build of it'), async t => {
  t.has(await said(t, row('runtime')), 'There is no speech program for this kind of computer', 'the program says why');
  for (const id of ['runtime', TURBO, LARGE]) { const s = await said(t, row(id)); t.has(s, 'Not available', `${id}: not available`); t.lacks(s, 'to download', `${id}: and no size of a download nobody can make`); }
});

page('speech to text: the graphics card', at('card not ready'), async t => {
  const g = await said(t, row('gpu'));
  for (const words of ['Found, not ready', 'NVIDIA GeForce GTX 1650', 'NVIDIA GPU found, but speech-to-text acceleration is not ready.', 'CPU transcription will still work.',
    'Missing: cuBLAS for CUDA 12 (libcublas.so.12 was not found)', 'For GPU acceleration this installation needs:', 'an NVIDIA graphics driver that runs CUDA 12 programs', 'cuBLAS for CUDA 12', 'How to enable GPU acceleration', 'cuDNN is not needed with this version of the speech program.'])
    t.has(g, words, `found and not ready: ${words}`);
  t.lacks(g.replace('cuDNN is not needed', ''), 'cuDNN', 'and asks for nothing it does not need');
  t.has(await t.attr(row('gpu') + ' a.plain', 'href'), '/lookup-and-languages/speech-to-text.html#how-to-enable-gpu-acceleration', 'the guide is linked at its place');
  t.eq(await t.text('[data-check]'), 'Check again', 'with a button to look again');
  t.has(await said(t, row('cpu')), 'CPU · ready', 'the processor is ready all the same');
  await t.press(row('gpu') + ' details.tech summary');
  const tech = await said(t, row('gpu') + ' details.tech');
  t.has(tech, 'Driver 595.91.07', 'the details name the driver'); t.has(tech, 'CPU int8', 'and how the processor counts');
  await t.later('the card is ready');
  await t.press('[data-check]');
  const ok = await said(t, row('gpu'));
  for (const words of ['GPU acceleration ready', 'NVIDIA GeForce RTX 4070', 'Automatic mode will use the graphics card for faster transcription. You can still choose CPU if you prefer.']) t.has(ok, words, `looked at again: ${words}`);
  t.lacks(ok, 'Missing', 'and nothing is missing');
  t.has(await said(t, '.modes'), 'Right now: NVIDIA GeForce RTX 4070', '«Processing» says it is used now');
  await t.later('the card cannot be looked at');
  await t.press('[data-check]');
  const lost = await said(t, row('gpu'));
  t.has(lost, 'took more than 30 seconds', 'a look that failed says why'); t.has(lost, 'No NVIDIA graphics card', 'and is not taken for a card');
});

for (const form of ['desk', 'mobile']) for (const theme of ['light', 'dark', 'sepia']) page(`speech to text, to look at: ${theme}, ${form}`, at('card not ready', form), async t => {
  await t.see(name => { Parseh.theme.set(name); for (const d of document.querySelectorAll('#sp details.tech')) d.open = true; }, theme);
  await t.settle();
  t.ok(await t.sideways() <= 0, 'nothing is wider than the screen', await t.sideways());
  t.eq(await t.see(() => [...document.querySelectorAll('#sp .it, #sp .lang-chip, #sp button, #sp a.plain, .band, .lang-chip .nat')].filter(e => e.offsetParent).filter(e => { const b = e.getBoundingClientRect(); return b.left < 0 || b.right > document.documentElement.clientWidth + 1; }).map(e => e.textContent.trim().slice(0, 40))), [], 'nor cut off at its edge');
  t.eq(await t.see(least => [...document.querySelectorAll('#sp button, #sp a.plain, #sp a.go')].filter(e => e.offsetParent && e.getBoundingClientRect().height < least).map(e => e.textContent), form === 'desk' ? 30 : 40), [], 'every button is large enough');
  t.eq(await faint(t, '.it-name, .it-for, .it-facts, .whomay span, .lang-chip span:not(.nat), details.tech dt, details.tech dd', 4.5), [], 'every word is readable on its ground');
  t.eq(await faint(t, '#sp .st', 3), [], 'and every mark of a state');
});

page('speech to text: a poll that is lost', at('nothing'), async t => {
  await t.press(get(TURBO));
  await t.move(5000);
  const lost = t.holdAnswer(/POST .*\/lookup\/api\/speech$/, {lose: 'before'});
  await t.move(1000);
  await lost.go();
  const then = await bar(t, TURBO);
  await t.move(10000);
  t.ok(lost.seen > 0 && await bar(t, TURBO) > then + 5, 'the bar goes on after it', [lost.seen, then, await bar(t, TURBO)]);
  // and one that a proxy answers for the computer: a 502, with a page for a body
  await t.see(() => { const real = window.fetch; window.proxied = 0; window.fetch = (...a) => /api\/speech$/.test(String(a[0].url || a[0])) && !window.proxied++ ? Promise.resolve(new Response('<html><body>Bad gateway</body></html>', {status: 502, headers: {'Content-Type': 'text/html'}})) : real(...a); });
  const later = await bar(t, TURBO);
  await t.move(10000);
  t.ok(await t.see(() => window.proxied) > 1 && await bar(t, TURBO) > later + 5, 'nor does a 502 end it', [later, await bar(t, TURBO)]);
  await t.press(stop(TURBO));
  await t.move(3000);
  t.has(await said(t, row(TURBO)), 'You stopped it', 'and «Stop» still stops');
});

page('speech to text: the keyboard', at('nothing'), async t => {
  await t.see(s => document.querySelector(s).focus(), get(TURBO));
  await t.key('Enter');
  t.eq(await on(t), 'data-stop=' + TURBO, 'Enter on «Get it» leaves the keyboard on «Stop»');
  await t.move(4000);
  t.eq(await on(t), 'data-stop=' + TURBO, 'and it stays there while the page is drawn again');
  await t.key('Enter');
  await t.move(3000);
  t.has(await said(t, row(TURBO)), 'You stopped it', 'where Enter stops it');
  await t.see(() => document.getElementById('sp_second_pass').focus());
  await t.choose('#sp_language', 'fa');
  t.eq([await on(t), await t.count('#sp #sp-second')], ['sp_second_pass', 1], 'the box of the second pass is kept, with the keyboard on it');
});

page('speech to text: the keyboard in a question', at('turbo'), async t => {
  await t.see(s => document.querySelector(s).focus(), drop(TURBO));
  await t.key('Enter');
  t.eq(await on(t), 'data-cancel=' + TURBO, 'a question has the keyboard on the answer that harms nothing');
  await t.key('Enter');
  t.eq(await on(t), 'data-remove=' + TURBO, 'and gives it back');
  await t.see(() => document.querySelector('[data-check]').focus());
  await t.key('Enter');
  t.eq(await on(t), 'data-check=', '«Check again» keeps it, though it is gone while the card is looked at');
});

page('speech to text: a press that never arrives', at('turbo'), async t => {
  const lose = async (route, press) => { const h = t.holdAnswer(route, {lose: 'before'}); await press(); await h.go(); await t.settle(); };
  await lose(/POST .*getspeech/, () => t.press(get(LARGE)));
  t.has(await said(t, row(LARGE)), LOST, '«Get it» that did not arrive says so');
  t.eq(await t.text(no(LARGE)), 'All right', 'with a way on');
  await t.press(no(LARGE));
  t.eq(await t.count(get(LARGE) + ':not([disabled])'), 1, 'and is there to press again');
  await t.press(drop(TURBO));
  await lose(/POST .*dropspeech/, () => t.press(yes(TURBO)));
  t.has(await said(t, row(TURBO)), LOST, 'so does «Remove»');
  await t.press(no(TURBO));
  t.eq([await t.count(drop(TURBO) + ':not([disabled])'), (await status(t)).models[TURBO].have], [1, true], 'and the model is still here');
  await t.press(get(LARGE));
  await t.move(2000);
  await lose(/POST .*stopspeech/, () => t.press(stop(LARGE)));
  t.has(await said(t, row(LARGE)), LOST, 'and «Stop»');
  await t.press(no(LARGE));
  await t.press(stop(LARGE));
  await t.move(3000);
  t.has(await said(t, row(LARGE)), 'You stopped it', 'which then stops it');
});

page('speech to text: the way there', at('hub'), async t => {
  const card = 'a.door[href="/settings/speech/"]';
  t.has(await said(t, card), 'Speech to text', 'Settings has a card for it'); t.has(await said(t, card), 'any device let in', 'which says who may');
  await t.press(card);
  t.ok(await t.count('#sp .it'), 'and opens it');
  await t.open('/settings/reading-help/');
  t.has(await said(t, '.foot.pointer'), 'speech to text has a page of its own', 'the reading help says where it is');
  t.eq([await t.count('.foot.pointer a[href="/settings/speech/"]'), await t.count('.sdoor[href="/settings/speech/"]')], [1, 1], 'with a link, and a place in the row of doors');
  t.lacks(await said(t, '#rh'), 'faster-whisper', 'and has none of it itself');
});

page('speech to text: the models of each language', at('languages'), async t => {
  const models = (await status(t)).models, rows = () => t.see(() => [...document.querySelectorAll('#sp [data-row]')].map(e => e.dataset.row).filter(id => !/^(runtime|cpu|gpu|align-)/.test(id)));
  t.eq((await rows()).sort(), Object.keys(models).sort(), 'every model is there');
  t.eq([await t.count('#sp img[src=x]'), await t.see(() => window.bad || 0)], [0, 0], 'a model\'s words are words, whatever they are');
  t.has(await said(t, row('de-turbo')), 'German <img src=x', 'and are shown as they are');
  for (const code of ['ar', 'de', 'en', 'es', 'fa', 'fr', 'hi', 'it', 'ja', 'tr', 'zh']) {          // (Catalan has no model of its own: those of every language serve it)
    await t.choose('#sp_language', code);
    t.eq((await rows()).sort(), Object.keys(models).filter(id => !models[id].languages.length || models[id].languages.includes(code)).sort(), `${code}: its own models and those of every language`);
  }
  await t.choose('#sp_language', 'hi');
  t.has(await said(t, row('hi-fast')), 'A verified package is not yet available.', 'one that cannot be had yet says why');
  t.eq(await t.count(get('hi-fast')), 0, 'and offers nothing to press');
  await t.choose('#sp_language', 'fa');
  t.has(await said(t, row('fa-accuracy')), 'Accuracy, slower', 'what a model is for is said');
  t.eq(await t.see(() => document.getElementById('sp_preferred_model').value), 'fa-fast', 'the one chosen for Persian is marked');
  await t.choose('#sp_preferred_model', 'fa-accuracy');
  await t.move(1000);
  t.ok((await t.text('#sp_model_preference_status')).startsWith('Saved'), 'another is saved', await t.text('#sp_model_preference_status'));
  t.eq((await status(t)).preferences.models_by_language, {fa: 'fa-accuracy', hi: 'hi-accuracy'}, 'for Persian, and Hindi keeps its own');
  await t.press('#sp_installed_only');
  t.eq((await rows()).sort(), ['fa-accuracy', 'fa-fast', TURBO].sort(), '«Installed only» leaves what is here');
  await t.press(row('fa-fast') + ' details.tech summary');
  const tech = await said(t, row('fa-fast') + ' details.tech');
  t.eq([models['fa-fast'].source, models['fa-fast'].revision].filter(w => typeof w === 'string' && !tech.includes(w)), [], 'the details say where it is from, and which version');
  await t.press('#sp_second_pass');
  await t.move(1000);
  t.ok((await t.text('#sp_preferences_status')).startsWith('Saved'), 'the second pass is let off, and it says so', await t.text('#sp_preferences_status'));
  await t.reload();
  t.eq([await t.see(() => document.getElementById('sp_second_pass').checked), (await status(t)).preferences.models_by_language.fa], [false, 'fa-accuracy'], 'it is off when the page is opened again, and the models are as they were');
});

page('speech to text: a model brought in a file', at('a package'), async t => {
  const id = 'it-turbo', bring = async (name, n) => { await choosing(t, name, n); await t.press(`[data-import="${id}"]`); };
  t.eq([await t.count(get(id)), await t.count(`[data-import="${id}"]`)], [0, 1], 'it is chosen, not fetched');
  await bring('wrong.zip', 17);
  t.has(await said(t, row(id)), 'does not match the expected package size', 'another file is refused before it is sent');
  t.eq(t.wrote(/import-package/).length, 0, 'and was not sent');
  await t.press(no(id));
  await bring('italian-prepared.zip', 16);
  await t.move(8000);
  t.has(await said(t, row(id)), 'Installed', 'the right one is taken and installed');
});
page('speech to text: a model brought in a file, stopped while it is sent', at('a package'), async t => {
  const id = 'it-turbo';
  t.holdAnswer(/import-package/);
  await choosing(t, 'italian-prepared.zip', 16);
  await t.press(`[data-import="${id}"]`);
  await t.press('[data-upload-stop]');
  t.has(await said(t, row(id)), 'cancelled', 'a file being sent can be stopped');
  t.eq(t.wrote(/stopspeech/).length, 1, 'and the computer is told');
  await t.press(no(id));
  t.eq(await t.count(`[data-import="${id}"]`), 1, 'and it can be chosen again');
});

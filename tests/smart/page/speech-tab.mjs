// SPDX-License-Identifier: GPL-3.0-or-later
/* A YOUTUBE VIDEO TRANSCRIBED ON THE ADD PAGE (youtube/lib/addstt.js over youtube/lib/tabcapture.js): the video loaded in the page, the tab recorded once while it plays,
   its sound sent in pieces, the words put up for review, the picture of the sound kept with the video.  The share: tests/smart/tabsound.mjs; the transcription's own worker,
   over the stand-in faster-whisper: scenes/videos-tab.py.  Chrome's own recorder, and the worker as a program: journey/videos-tab.mjs.  The recorder: page/videos-tab-module.mjs. */
import { page } from '../stage.mjs';
import { NO_WAVE } from '../scenes/books-hands.mjs';
import { said } from '../scenes/speech-hands.mjs';
import { misdrawn, tabsound } from '../tabsound.mjs';

const ID = 'zA1bC2dE3fG', OTHER = 'zD1eF2gH3iJ', BOX = '0:01\nCiao a tutti\n0:05\nA presto\n', OWN = 'my own words', WORDS = ['Buongiorno a tutti', 'oggi andiamo al mercato', 'compriamo la frutta'];
const tab = (name, conf, fn, {scene = 'a tab', lang = 'it', text = '', youtube = {[ID]: {length: 12}, [OTHER]: {length: 12}}, ...o} = {}) => page('a tab transcribed: ' + name, {scene: 'speech-adding/' + scene, youtube, refusals: [NO_WAVE, /transcribe\/(start|status|audio|marks|wave)/], ...o}, async t => {
  t.said = []; t.page.on('dialog', d => { t.said.push(d.message()); return d.accept(); });
  await t.page.addInitScript(tabsound, conf);
  if (o.before) await t.page.addInitScript(o.before);
  await t.open('/youtube/add/?src=yt&by=empty');
  await t.fill('#url', 'https://www.youtube.com/watch?v=' + ID);
  await t.choose('#lang', lang);
  if (text) await t.fill('#transcript', text);
  await fn(t);
});
const state = t => t.attr('#stt', 'data-state'), note = t => said(t, '#stt_note'), box = t => t.see(() => document.querySelector('#transcript').value), became = t => t.later('what became of it');
const comes = async (t, want, most = 40) => { for (let k = 0; k < most && await state(t) !== want; k++) await t.move(500); t.eq(await state(t), want, 'the block comes to be: ' + want); };
const ready = async t => { await t.press('#stt_go'); await comes(t, 'ready'); await t.see(() => __yt.calls.splice(0)); };
const record = async (t, wait = 2000) => { await t.press('#stt_rec', {settle: false}); await t.move(wait); };
const use = async t => { await comes(t, 'review'); await t.press('#stt_use'); await comes(t, 'idle'); };
/* [recording, readers open, tracks alive, videos in the frame] */
const held = t => t.see(() => [ParsehTabCapture.busy(), __tab.contexts.filter(c => c.state !== 'closed').length, __tab.streams.flatMap(s => s.getTracks()).filter(t => t.readyState === 'live').length, document.querySelectorAll('#stt_frame iframe').length]);
const LET_GO = [false, 0, 0, 0], sent = t => t.wrote(/api\/transcribe\//).map(a => a.path.replace(/^.*\/transcribe\//, '')).filter(p => !/^status/.test(p));
const frame = t => t.see(() => { const f = document.querySelector('#stt_frame iframe'), r = f.getBoundingClientRect(); return r.width >= 200 && r.height >= 200 && !f.closest('[hidden]'); });
/* what is not where it must be: the block, or the window over the page while that is open */
const amiss = t => t.see(() => {
  const w = document.getElementById('stt_workspace'), open = w && w.open, s = open ? w : document.getElementById('stt'), r = s.getBoundingClientRect(), wide = document.documentElement.clientWidth, bad = [];
  if (open && (r.left < -1 || r.right > wide + 1)) bad.push('the window is wider than the screen');
  if (document.documentElement.scrollWidth > wide + 1) bad.push('the page scrolls sideways');
  for (const e of s.querySelectorAll('*')) { const b = e.getBoundingClientRect(); if (e.getClientRects().length && !e.closest('[hidden]') && b.width && (b.left < r.left - 1 || b.right > r.right + 1)) bad.push((e.id || e.tagName) + ' sticks out'); }
  if (open) { const h = w.querySelector('.stt-workspace-head').getBoundingClientRect();
    if (h.left < r.left - 1 || h.right > r.right + 1 || h.top < r.top - 1 || h.bottom > r.bottom + 1) bad.push('its title bar is not in it');
    if (w.querySelector('.stt-workspace-columns').getBoundingClientRect().top < h.bottom - 1) bad.push('its content begins under its title bar');
    for (const id of ['stt_workspace_title', 'stt_back']) { const e = document.getElementById(id), b = e.getBoundingClientRect(), hit = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2); if (!(b.top >= 0 && b.bottom <= innerHeight && hit && e.contains(hit))) bad.push(id + ' is not on the screen'); } }
  return bad;
});
/* a time given back on the way, and nothing kept of it */
const nothing = async (t, name, jobs = ['cancelled']) => t.eq([await held(t), (await became(t)).slice(0, 3)], [LET_GO, [jobs, [], 0]], name);

tab('the whole road', {}, async t => {
  const how = await said(t, '#stt_how');
  t.all([/real time/, /from its beginning/, /this tab/, /Share tab audio/, /in front/], r => r.test(how), 'before anything, it says that it takes as long as the video, and what to do');
  t.eq([await t.see(() => __tab.asked.length), await t.count('#stt_frame iframe'), t.tube.asked.length, await t.shown('#stt_rec'), await t.shown('#stt_go')], [0, 0, 0, false, true], 'nothing is shared, no video is loaded, nothing was asked of YouTube; the one action is Transcribe');
  await ready(t);
  t.eq([await t.see(() => __yt.players.at(-1)._.id), t.said.length, await frame(t), await t.see(() => __tab.asked.length)], [ID, 1, true, 0], 'pressed: a box with words in it is asked about, once; the video is on the screen, large enough; the tab is not shared yet');
  t.all([/Start recording/, /Share tab audio/, /in front/], r => r.test(t.how), 'and the page says what the next press will do', t.how = await said(t, '#stt_how'));
  const behind = await t.see(() => { const w = document.getElementById('stt_workspace'), b = document.getElementById('subedit'); b.scrollIntoView({block: 'center'}); const r = b.getBoundingClientRect(); b.focus(); return [w.matches(':modal'), w.contains(document.getElementById('stt_frame')), w.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)), document.activeElement === b]; });
  t.eq([behind, await t.count('.se-box'), await amiss(t)], [[true, true, true, false], 0, []], 'the video waits in a window over the page: «Edit the transcript…», which would play a second one, cannot be reached');
  await record(t, 3000);
  t.eq([await state(t), await t.see(() => __tab.asked.length)], ['recording', 1], '«Start recording»: Chrome is asked, once, and it records');
  t.has(await said(t, '#stt_say'), /^Recording 0:0[23] \/ 0:12…$/, 'it counts against the video\'s length');
  const bar = Number(await t.attr('#stt_bar', 'aria-valuenow')); await t.move(3000);
  t.eq([Number(await t.attr('#stt_bar', 'aria-valuenow')) > bar, await t.shown('#stt_go'), await t.shown('#stt_cancel'), await frame(t)], [true, false, true, true], 'the bar moves with the video; there is Cancel and no second start; the video stays on the screen');
  await comes(t, 'review');
  t.eq([await box(t), t.said.length, (await held(t)).slice(0, 3)], [BOX, 1, [false, 0, 0]], 'the words are put up for review: the box is as it was, and the tab is let go');
  await t.press('#stt_use'); await comes(t, 'idle');
  t.eq([t.said.length, /^Replace the transcript in the box with this reviewed transcript\?/.test(t.said[1])], [2, true], 'used, they replace the person\'s own only when that is agreed to');
  const read = (await t.post('/youtube/api/transcript', {transcript: await box(t), lang: 'it'})).captions;
  t.eq([read.map(c => c.text), read.filter((c, i) => Math.abs(c.start - [0, 2.5, 6][i]) > .3)], [WORDS, []], 'one caption each, at the video\'s own times');
  t.has(await note(t), /The transcript is in the box: 3 captions/, 'which it says');
  t.eq(await held(t), LET_GO, 'the video is out of its frame');
  const [heard, ...more] = await t.later('what the transcriber was given');
  t.eq([more.length, heard.samples >= 192000 && heard.samples <= 200000, heard.peak > .3, heard.language, heard.device], [0, true, true, 'it', 'cpu'], 'the transcriber was given the twelve seconds the tab sounded');
  t.eq(await became(t), [['done'], [], 1, []], 'the temporary sound is gone, the picture of it is held, and no video was added');
  const [wave] = await t.later('the picture held');
  t.eq([wave.rate, wave.peaks.length, Math.max(...wave.peaks)], [20, 241, 1], 'twenty numbers a second, the loudest 1');
  const calls = sent(t), last = calls.findIndex(c => /^audio\?.*last=1/.test(c)), pieces = calls.filter(c => /^audio\?/.test(c) && !/last=1/.test(c)).map(c => Number(/offset=(\d+)/.exec(c)[1]));
  t.eq([pieces, last > -1, ...['marks', 'wave'].map(k => { const i = calls.findIndex(c => c.startsWith(k)); return i > -1 && i < last; }), calls.findIndex(c => c.startsWith('result')) > last], [[0, 80000, 160000].slice(0, pieces.length), true, true, true, true], 'the sound went in pieces, in order, its marks and its picture before the last, and the words were asked for after it');
  t.eq(pieces.length >= 2, true, 'in more than one');
  await t.press('#empty'); await t.move(2000);
  t.has(await t.see(() => location.pathname), new RegExp(`/youtube/v/${ID}/$`), 'and the video is made as a pasted transcript makes one');
  const [beside] = await t.later('the pictures beside the videos');
  t.eq([JSON.parse(beside), Object.keys(JSON.parse(beside)), (await became(t))[2]], [wave, ['rate', 'peaks'], 0], 'the picture of its sound lands beside it, and is held no more');
}, {text: BOX});
tab('the mobile layout', {}, async t => {
  await ready(t);
  t.eq(await t.see(() => { const w = document.getElementById('stt_workspace'); return [document.documentElement.getAttribute('data-mode'), w.open, w.contains(document.getElementById('stt_frame'))]; }), ['mobile', false, false], 'no window comes over the page: the video is in it');
  await t.press('#subedit');
  t.eq([await t.count('.se-box'), await t.see(() => document.getElementById('parseh-toast').textContent)], [0, 'the video in the frame above is being recorded — finish or cancel that first'], '«Edit the transcript…», which would play a second one, is put off, in words');
  await t.press('#stt_cancel'); await comes(t, 'idle');
}, {text: BOX, mobile: true});
tab('a length rounded up', {over: .6}, async t => {
  await ready(t); await record(t); await comes(t, 'review');
  t.eq(/stopped moving/.test(await note(t)), false, 'it ends with the video, and does not say that the video stopped');
  await t.press('#stt_use'); await comes(t, 'idle');
  t.has(await note(t), /The transcript is in the box: 3 captions/, 'the words are in the box');
  const [heard] = await t.later('what the transcriber was given');
  t.eq([heard.samples >= 192000 && heard.samples <= 240000, await held(t), (await became(t)).slice(0, 3)], [true, LET_GO, [['done'], [], 1]], 'it did not wait ten seconds more; all is let go, and the picture is held');
});
for (const [name, answer, says] of [['a share without its sound', 'silent', 'The share came without its sound — share this tab again and turn on “Share tab audio”.'],
  ['a share that is refused', 'refused', 'The browser was not allowed to record this tab. Press Start recording again, choose this tab, and press “Share”.']])
  tab(name, {answer}, async t => {
    await ready(t); await record(t, 300);
    t.eq([await note(t), await state(t), await t.shown('#stt_rec')], [says, 'ready', true], 'said at once, with what to do, and it can be pressed again');
    t.eq([await t.see(() => __yt.calls), sent(t).filter(c => /^(audio|marks|wave)/.test(c)), (await became(t))[0]], [[], [], ['awaiting-audio']], 'the video was not touched and nothing was sent: the computer still waits');
    await t.see(() => { __tab.answer = ''; }); await record(t, 1000);
    t.eq(await state(t), 'recording', 'pressed again, and shared with its sound, it records');
    await t.press('#stt_cancel'); await comes(t, 'idle');
    await nothing(t, 'cancelled, nothing of it is left');
  });
tab('cancelled while it records', {}, async t => {
  await ready(t); await record(t, 6500);
  t.eq((await became(t))[1].length, 1, 'a piece of the sound is on the computer');
  await t.press('#stt_cancel'); await comes(t, 'idle'); await t.move(1000);
  const calls = await t.see(() => __yt.calls.map(c => c[0]));
  t.eq([calls.includes('playVideo'), calls.includes('pauseVideo'), await box(t)], [true, true, OWN], 'the video played and was stopped, and the box is as it was');
  await nothing(t, 'the video, the tab and the sound on the computer are gone, and nothing is held');
  t.eq([sent(t).includes('cancel'), sent(t).filter(c => /^wave|last=1/.test(c))], [true, []], 'the computer was told, and sent neither a picture nor a last piece');
  await ready(t); await t.press('#stt_cancel'); await comes(t, 'idle');
}, {text: OWN});
for (const [how, at, ends] of [['a little', 1500, false], ['for five seconds', 5000, false], ['to its end', 13000, true]])
  tab('a video the person played first, ' + how, {}, async t => {
    await ready(t); await t.tube.person('play'); await t.move(at); if (!ends) await t.tube.person('pause'); await t.move(100);
    await record(t);
    t.eq([await state(t), await note(t)], ['recording', ''], 'it goes back to the beginning and records: its own way back is no ad');
    await comes(t, 'review');
    const [heard] = await t.later('what the transcriber was given'), [wave] = await t.later('the picture held');
    t.eq([heard.samples >= 192000 && heard.samples <= 200000, misdrawn(wave.peaks, [1, 3, 5, 7, 9, 10])], [true, []], 'the whole of it, from its beginning, each sound at its own second');
  });
tab('a second one meanwhile, from another browser', {}, async t => {
  await ready(t); await record(t, 1000);
  await t.see(() => { localStorage.removeItem('yt_add_stt_state'); });                    // (what this browser remembers of it: another one, or another device, has none)
  const b = await t.second('/youtube/add/?src=yt&by=empty');
  b.page.on('dialog', d => d.accept());                                                  // (the text in the box is the first page's draft)
  await b.fill('#url', 'https://www.youtube.com/watch?v=' + ID); await b.choose('#lang', 'it'); await b.press('#stt_go'); await t.move(1000);
  t.eq([await note(b), await state(b), await b.count('#stt_frame iframe'), await b.shown('#stt_go')], ['Another transcription is running. Wait for it to finish, or stop it from the page that started it.', 'idle', 0, true], 'it is refused in words, loads no video, and is not stuck');
  await t.press('#stt_cancel'); await comes(t, 'idle');
}, {text: 'a'});
tab('in Persian, in a narrow window, from right to left', {}, async t => {
  await t.resize(390, 820); await t.see(() => { document.documentElement.dir = 'rtl'; });
  t.eq(await amiss(t), [], 'before it: all of the block is on the screen');
  t.has(await said(t, '#stt_lang'), /Persian.*فارسی|فارسی.*Persian/, 'the language is named, in its own words too');
  await ready(t);
  t.eq([await amiss(t), await frame(t)], [[], true], 'with the video: it fits, and the video is no smaller than YouTube plays');
  await record(t); t.has(await said(t, '#stt_say'), /^Recording \d:\d\d \/ 0:12…$/, 'it counts'); t.eq(await amiss(t), [], 'while it records it fits');
  await comes(t, 'review'); t.eq(await amiss(t), [], 'in review it fits');
  await t.press('#stt_use'); await comes(t, 'idle');
  t.eq([(await box(t)).split('\n').filter((_, i) => i % 2), await amiss(t), await t.shown('#stt_tied')], [['سلام دنیا', 'خداحافظ'], [], true], 'the words are in the box, which fits, and is tied to its video');
  await t.fill('#url', 'https://www.youtube.com/watch?v=' + OTHER);
  t.eq(await t.shown('#stt_tied'), false, 'another address: it is tied no more');
  t.has(await note(t), /no longer tied to speech to text: the video changed/, 'which it says');
  await t.choose('#lang', 'fa'); await t.press('#empty'); await t.move(2000);
  t.eq([(await became(t)).slice(2), await t.later('the pictures beside the videos')], [[1, [OTHER]], []], 'and the other video is made without the picture of a sound that is not its own');
}, {scene: 'a tab, in Persian', lang: 'fa'});
for (const [name, later, says] of [['a piece that went missing', 'a piece of the sound is lost', 'A piece of the recording went missing on its way, so it was stopped.'], ['no room on the computer', 'the disk is full', 'There was not enough disk space to finish the capture.']])
  tab(name, {}, async t => {
    await ready(t); await record(t, 6500); await t.later(later); await t.move(5000);
    t.eq([await note(t), await state(t), await box(t)], [says, 'idle', OWN], 'said in a sentence; the box is as it was');
    await nothing(t, 'the video, the tab and the sound on the computer are gone', [later === 'the disk is full' ? 'failed' : 'cancelled']);
  }, {text: OWN});
tab('the sharing stopped by the person', {}, async t => {
  await ready(t); await record(t, 3000); await t.see(() => __tab.stop()); await t.move(500); await comes(t, 'idle');
  t.eq([await note(t), await box(t)], ['The tab stopped being shared while its sound was being recorded.', OWN], 'said; the box is as it was');
  await nothing(t, 'and nothing of it is left');
}, {text: OWN});
for (const [how, opens] of [['opened again in a second tab', t => t.second('/youtube/add/?src=yt&by=empty')],
  ['duplicated', async t => { await t.see(() => { window.open(location.href); }); return t.opened(); }]])
  tab('the page ' + how + ' while it records', {}, async t => {
    await ready(t); await record(t, 4000);
    const b = await opens(t); await t.move(1500);
    t.eq([await note(b), await state(b), await b.shown('#stt_go')], ['A video is being recorded in another tab of this browser. Keep that tab in front until it is done.', 'idle', true], 'it says that a recording is going on in the other tab');
    t.eq([(await became(t))[0], await state(t), sent(t).includes('cancel')], [['receiving'], 'recording', false], 'and touches nothing of it: the recording goes on');
    await b.fill('#url', 'https://www.youtube.com/watch?v=' + OTHER); await t.move(500);           // (what is written there is remembered, for every tab)
    await use(t);
    const [heard] = await t.later('what the transcriber was given');
    t.eq([(await box(t)).split('\n').filter((_, i) => i % 2), heard.samples >= 192000, (await became(t)).slice(0, 3)], [WORDS, true, [['done'], [], 1]], 'to its end: all of the sound arrives, and its words are in the box');
  });
tab('another video in a second tab while the first is transcribed', {}, async t => {
  await t.later('it is slow'); await ready(t); await record(t, 1000);
  const b = await t.second('/youtube/add/?src=yt&by=empty'); await b.fill('#url', 'https://www.youtube.com/watch?v=' + OTHER); await t.move(1000);
  await comes(t, 'working');
  await b.open('/youtube/add/?src=yt&by=empty'); await t.move(500);
  t.eq([await b.see(() => document.querySelector('#url').value.endsWith('zD1eF2gH3iJ')), await note(b), await state(b)], [true, 'A transcription is running in another tab of this browser.', 'idle'], 'loaded with its own video, it says that one is running in the other tab');
  t.eq([await state(t), sent(t).includes('cancel')], ['working', false], 'and touches nothing of it');
  await comes(t, 'review', 200); await t.press('#stt_use'); await comes(t, 'idle');
  t.eq((await box(t)).split('\n').filter((_, i) => i % 2), ['سلام دنیا', 'خداحافظ'], 'whose words come');               // (the slow transcriber's own)
});
tab('the page loaded again while it records', {}, async t => {
  await ready(t); await record(t, 6500);
  await t.see(() => { dispatchEvent(new PageTransitionEvent('pagehide')); }); await t.settle();
  await t.open('/youtube/add/?src=yt&by=empty'); await t.move(1500);
  t.eq([(await became(t)).slice(0, 3), await state(t), await t.shown('#stt_go')], [[['cancelled'], [], 0], 'idle', true], 'its own recording is let go as the page goes, and Transcribe is there');
}, {text: BOX});
tab('the page loaded again after the browser ended it with no word', {}, async t => {
  await ready(t); await record(t, 6500);
  await t.open('/youtube/add/?src=yt&by=empty'); await t.move(1500);
  t.eq([await note(t), await state(t), await t.shown('#stt_go')], ['The recording was stopped when the page was left, so nothing was written. Press Transcribe to start again.', 'idle', true], 'it finds its own job, whose recording cannot go on: it says so');
  t.eq((await became(t)).slice(0, 3), [['cancelled'], [], 0], 'and tells the computer to let it go');
}, {text: BOX, before: () => { addEventListener('pagehide', e => { if (e.isTrusted) e.stopImmediatePropagation(); }, true); }});
tab('the page left', {}, async t => {
  await ready(t); await record(t, 6500);
  t.eq(await t.see(() => { const e = new Event('beforeunload', {cancelable: true}); dispatchEvent(e); return e.defaultPrevented; }), true, 'the browser asks before the page is left while it records');
  await t.see(() => { dispatchEvent(new PageTransitionEvent('pagehide')); }); await t.settle();        // (what is sent from a page that has gone does not reach the stage: the journey leaves one)
  t.eq((await became(t)).slice(0, 3), [['cancelled'], [], 0], 'left, the computer is told, and the sound there is gone');
}, {text: BOX});
tab('YouTube out of reach', {}, async t => {
  await t.press('#stt_go'); await t.move(1000); await comes(t, 'idle');
  t.eq([await note(t), await t.shown('#stt_go')], ['YouTube’s player could not be fetched — Parseh itself is answering, so it is YouTube this computer cannot reach.', true], 'said to be YouTube and not Parseh, and Transcribe is there again');
  await nothing(t, 'the computer was told to let it go');
}, {youtube: {script: 'away'}});

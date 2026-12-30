// SPDX-License-Identifier: GPL-3.0-or-later
/* A SOUND IN PLACE OF A VIDEO: the page that adds one, by its path or sent; the player with a bar where the picture would be, on a
   computer and in the app's pages; a card cut from it; a file that has gone.  That it is heard: journey/videos-played.mjs. */
import { Buffer } from 'node:buffer';
import { page } from '../stage.mjs';

const RATIO = 9 / 16;
const looks = t => t.text('#filmlook'), says = t => t.text('#filmsend .filmsay');
const path = async (t, v) => { await t.fill('#path', v); await t.see(() => document.querySelector('#path').dispatchEvent(new Event('change', {bubbles: true}))); await t.settle(); };
/* (what a file holds goes down the stage's pipe only as bytes the page has read: sent as a file, the browser keeps it to itself) */
const readable = t => t.see(() => { const send = XMLHttpRequest.prototype.send; XMLHttpRequest.prototype.send = function (b) { if (b instanceof Blob) b.arrayBuffer().then(x => { if (this.readyState) send.call(this, x); }); else send.call(this, b); }; });
const chosen = async (t, ...files) => { await readable(t); await t.page.setInputFiles('#filmsend input[type=file]', files); await t.settle(); };
/* the bar's drawing: how much of its width has something in it */
const painted = (t, sel = '#sndwave') => t.see(sel => { const c = document.querySelector(sel); if (!c || !c.width) return null; const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, cols = new Set();
  for (let i = 3; i < d.length; i += 4) if (d[i]) cols.add((i - 3) / 4 % c.width); return cols.size / c.width; }, sel);
const at = t => t.see(() => { const f = document.querySelector('#film'); return f.currentTime / f.duration; });
const is = t => t.see(() => ({kind: document.documentElement.dataset.kind, film: (document.querySelector('#film') || {}).tagName, frames: document.querySelectorAll('#vid iframe').length, videos: document.querySelectorAll('video').length}));
const SOUND = {kind: 'audio', film: 'AUDIO', frames: 0, videos: 0};
const inside = b => b && b.w > 0 && b.h > 0 && b.left >= -0.5 && b.top >= -0.5 && b.right <= b.W + 0.5 && b.bottom <= b.H + 0.5;

page('a sound added by its path', {scene: 'videos-film/add', open: true, refusals: [/film\/look$/]}, async t => {
  const n = t.notes;
  t.eq([await t.shown('#src-film'), await t.shown('#filmsend'), (await t.text('#src-film label')).trim().split('\n')[0], await t.text('#q1 [data-src=film] b')], [true, true, 'The video or sound', 'A video or a sound on this machine'], 'the page asks for a video or a sound, or to send one');
  await path(t, n['lesson.mp3']);
  t.has(await looks(t), /^A sound with no picture \(mp3, .*, 0:44\).*waveform/, 'its path left: what it is, how long, and that a bar is shown for a picture');
  t.lacks(await looks(t), 'playable copy', 'and nothing to warn of');
  await path(t, n['radio.wma']);
  t.eq([/playable copy is made/.test(await looks(t)), await t.see(() => document.querySelector('#filmlook').classList.contains('warn'))], [true, true], 'one no browser plays: a warning says that a copy will be made');
  await path(t, '/nowhere/lost.mp3');
  t.has(await looks(t), 'no file at', 'one that is not there: said');
  await path(t, n['picture.mp4']);
  t.has(await looks(t), /^A video \(mp4, /, 'a film is said to be one');
  await path(t, n['lesson.mp3']);
  await t.choose('#lang', 'en');
  await t.fill('#transcript', n.words);
  await t.press('#empty');
  const id = new URL(t.page.url()).pathname.split('/')[3];
  t.eq((await t.later('what is on the disk')).map(f => f.split('/').slice(-2).join('/')), ['annotations.json', 'media.mp3', 'transcript.txt', 'video.json'].map(f => id + '/' + f), 'started empty, it is a video as any other, with its sound beside it');
  t.eq([await is(t), await t.count('.seg .fa .w') > 0], [SOUND, true], 'and its player opens');
});

page('a sound sent', {scene: 'videos-film/add', open: true, refusals: [/film\/look$/]}, async t => {
  const n = t.notes, sends = () => t.wrote(/api\/film\?/).length, dir = async () => (await t.later('what is on the disk')).filter(f => f.startsWith('.incoming')).map(f => f.split('/').pop());
  await chosen(t, n['lesson.mp3']);
  t.has(await says(t), /^lesson\.mp3 is \d.*: a sound\. This computer has .* free\. .*depends on the connection/, 'chosen: its size, its kind and the room there is are said');
  t.eq([sends(), await t.shown('#filmsend .filmgo')], [0, true], 'before a byte of it goes; then it can be sent');
  await t.press('#filmsend .filmgo');
  t.has(await says(t), /^Sent: lesson\.mp3/, 'sent: said');
  t.eq([(await t.see(() => document.querySelector('#path').value)).endsWith('/lesson.mp3'), await dir()], [true, ['lesson.mp3']], 'its path is put where a path is typed, and it is on the computer');
  t.has(await looks(t), 'A sound with no picture (mp3, ', 'the page looks at it as at any path');
  await t.choose('#lang', 'en');
  await t.fill('#transcript', n.words);
  await t.press('#empty');
  t.eq([await is(t), await dir()], [SOUND, []], 'started, its player opens, and nothing waits any more');
  await t.open('/youtube/add/?src=film&by=llm');
  await chosen(t, n['lesson.mp3']);
  await t.press('#filmsend .filmgo');
  await t.choose('#lang', 'en');
  await t.fill('#transcript', n.words);
  await t.press('#prepare');
  const prompt = await t.see(() => document.querySelector('#prompt').value);
  t.eq([/a recording on the reader's own machine, not on YouTube/.test(prompt), /a film on the reader's own machine/.test(prompt)], [true, false], 'the prompt calls it a recording');
  await t.page.setInputFiles('#filmsend input[type=file]', {name: 'notes.txt', mimeType: 'text/plain', buffer: Buffer.from('not a sound')});
  await t.settle();
  t.eq([/name the file with its extension/.test(await says(t)), await t.shown('#filmsend .filmgo')], [true, false], 'a text is refused when it is chosen, and there is nothing to send');
});

page('a sound sent, stopped', {scene: 'videos-film/add', open: true}, async t => {
  await chosen(t, t.notes['lesson.mp3']);
  const h = t.holdAnswer(/POST .*api\/film\?/, {lose: 'before'});
  await t.press('#filmsend .filmgo');
  t.has(await says(t), 'the computer did not answer — nothing was kept', 'the computer lost on the way: said');
  t.eq([await t.shown('#filmsend .filmgo'), await t.shown('#filmsend .filmstop'), await t.see(() => document.querySelector('#path').value)], [true, false, ''], 'it can be sent again, and no path is written');
  await h.go();
  const g = t.holdAnswer(/POST .*api\/film\?/);
  await t.press('#filmsend .filmgo');
  t.eq([await t.shown('#filmsend .filmstop'), await t.shown('#filmsend .filmbar'), await t.see(() => document.querySelector('.filmpick').disabled)], [true, true, true], 'while it goes: a bar, a way to stop it, and no second file');
  await t.press('#filmsend .filmstop');
  t.eq([/^Stopped/.test(await says(t)), await t.see(() => document.querySelector('#path').value), await t.shown('#filmsend .filmgo')], [true, '', true], 'stopped: said, and no path is written');
  await g.go();
});

page('a sound sent from another device', {scene: 'videos-film/add', open: true, form: 'mobile', cookies: {parseh_mode: 'browser'}, storage: {parseh_mode: 'browser'}}, async t => {
  await chosen(t, t.notes['lesson.mp3']);
  t.eq(await t.sideways(), 0, 'the page is no wider than its screen');
  for (const s of ['#path', '#filmsend .filmpick', '#filmsend .filmgo', '#filmsend .filmsay']) { const b = await t.box(s); t.ok(b.left >= 0 && b.right <= b.W && b.h >= (/pick|go/.test(s) ? 30 : 1), `${s} is within it, and can be pressed`, b); }
  await t.press('#filmsend .filmgo');
  t.has(await says(t), /^Sent: lesson\.mp3/, 'and it is sent');
});

page('the player of a sound', {scene: 'videos-film/sound', open: true, refusals: [/waveform\.json$/]}, async t => {
  t.eq([await is(t), await t.attr('#sndwave', 'data-shape')], [SOUND, 'wave'], 'a bar with the shape of its sound where the picture would be');
  const b = await t.box('#vid');
  t.ok(b.w > 400 && b.h < 190, 'as low as a bar', b);
  t.ok(await painted(t) > 0.6, 'and drawn along its whole width', await painted(t));
  t.eq(await t.see(() => ['#grip', '#sbs', '#ashotrow'].filter(s => { const e = document.querySelector(s); return e && getComputedStyle(e).display !== 'none'; })), [], 'nothing that needs a picture is drawn');
  const w = await t.box('#sndwave'), y = w.top + w.h / 2;
  await t.page.mouse.click(w.left + w.w / 2, y); await t.settle();
  t.near(await at(t), 0.5, 0.02, 'pressed in the middle, it goes to the middle');
  await t.drag([w.left + w.w * 0.2, y], [w.left + w.w * 0.8, y]);
  t.near(await at(t), 0.8, 0.02, 'dragged, it goes where it is let go');
  await t.see(() => ParsehPlayer.seek(7)); await t.settle();
  t.eq(await t.see(() => [ParsehPlayer.kind(), ParsehPlayer.ready(), ParsehPlayer.paused(), Math.round(ParsehPlayer.time())]), ['film', true, true, 7], 'whatever drives a film drives it');
  t.has(await t.attr('#dl', 'title'), 'the sound itself and its glosses', 'what is downloaded is said to be a sound');
  await t.press('#captimes');
  t.ok(await painted(t, '.tl-wave') > 0.3 && await t.count('.tl-band') > 3, 'the captions\' times are drawn over its sound', [await painted(t, '.tl-wave'), await t.count('.tl-band')]);
  await t.key('Escape');
  t.eq(await t.shown('.tl-root'), false, 'and put away again');
});

page('the player of a film', {scene: 'videos-film/film', open: true}, async t => {
  t.eq([await is(t), await t.count('#sndbar'), await t.shown('#grip')], [{kind: 'video', film: 'VIDEO', frames: 0, videos: 1}, 0, true], 'a film is shown as a film, with its corner to pull');
  const b = await t.box('#vid');
  t.near(b.h / b.w, RATIO, 0.03, 'and in the shape of one');
});

page('a sound where ffmpeg is not', {scene: 'videos-film/no ffmpeg', open: true, refusals: [/film\/wave$/, /waveform\.json$/]}, async t => {
  t.eq([await t.attr('#sndwave', 'data-shape'), await t.shown('.sndsay')], ['plain', true], 'the bar is a plain line');
  t.has(await t.text('.sndsay'), /ffmpeg is not installed.*plain track/, 'and says why');
  const w = await t.box('#sndwave');
  await t.page.mouse.click(w.left + w.w * 0.75, w.top + w.h / 2); await t.settle();
  t.near(await at(t), 0.75, 0.02, 'it goes where it is pressed all the same');
});

// (the card is shown in a frame that may run no script: the stage's own is refused there)
page('a card from a sound', {expect: [/^logged: Blocked script execution in 'about:srcdoc'/], scene: 'videos-film/sound', open: true, storage: {yt_card_target: 'deck'}, refusals: [/waveform\.json$/]}, async t => {
  await t.see(() => ParsehPlayer.seek(13)); await t.settle();
  const w = await t.see(() => { const r = document.querySelector('.seg[data-i="2"] .w[data-j="0"] .wd').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; });
  await t.page.keyboard.down('Alt'); await t.page.mouse.click(...w); await t.page.keyboard.up('Alt'); await t.settle();
  t.eq([await t.shown('#anki'), await t.shown('#ashotrow'), await t.see(() => document.querySelector('#ashot').disabled && document.querySelector('#ashotwhy').textContent), await t.see(() => document.querySelector('#asnd').disabled)], [true, false, 'this is a sound: there is no picture', false], 'its sheet has no picture to take, and a recording to cut');
  await t.press('#atdeck');
  await t.fill('#adecknew', 'Il suono');
  await t.press('#asnd');
  t.ok(await t.shown('.pc-cut'), 'the cutting opens over it');
  await t.press('.pc-cut .pc-save');
  await t.press('.pc-cut .pc-use');
  const clip = (await t.text('#asndname')).split(' · ')[0];
  t.eq([/\.mp3$/.test(clip), await t.count('.pc-root'), await t.shown('#asndprev')], [true, 0, true], 'cut and used, it is on the card');
  await t.press('#asave');
  t.has(await t.text('#astat'), /^added ✓/, 'the card goes into the deck');
  const d = await t.later('the deck');
  t.eq([d.items.length, d.audio, d.images, /(front|back)-audio: audio\//.test(d.items[0].markdown), /image/.test(d.items[0].markdown)], [2, 1, 0, true, false], 'one each way, with its recording, and no picture');
  t.has(d.items[0].origin.url, new RegExp(`${t.notes.video}#t=${Math.floor(d.items[0].origin.time)}$`), 'and the moment it was cut at');
});

for (const form of ['mobile', 'mobile-turned'])
  page(`a sound in the pages of a hand, ${form}`, {scene: 'videos-film/sound', open: true, form: 'mobile', refusals: [/waveform\.json$/]}, async t => {
    if (form === 'mobile') {
      t.eq([await is(t), await t.see(() => document.documentElement.classList.contains('m-player')), await t.shown('.nc-dock')], [SOUND, true, true], 'the player of a hand, with its controls below');
      t.eq([await t.sideways(), inside(await t.box('#vid')), inside(await t.box('#sndwave'))], [0, true, true], 'the bar is on the screen');
      t.ok(await painted(t) > 0.6, 'and drawn', await painted(t));
      t.eq(await t.shown('#novid .novid-send'), false, 'nothing offers to send another file');
      const b = await t.box('#sndwave');
      await t.tapAt(b.left + b.w * 0.25, b.top + b.h / 2);
      t.near(await at(t), 0.25, 0.03, 'touched, it goes where it is touched');
      return;
    }
    await t.resize(844, 390);
    t.eq([await t.see(() => document.body.classList.contains('sbs')), inside(await t.box('#vid'))], [false, true], 'turned, the bar stays above the words: there is no picture to put beside them');
    await t.see(() => ParsehPlayer.seek(7.5)); await t.settle();
    await t.press('header .m-vfull');
    t.eq([await t.see(() => document.documentElement.classList.contains('m-vfullon')), await t.shown('.m-subs .m-subline .w')], [true, true], 'on the whole screen the line being said is under it');
    for (const s of ['#vid', '#sndwave', '.m-subs']) t.ok(inside(await t.box(s)), `${s} is on the screen`, await t.box(s));
    const w = (await t.box('#vid')).w;
    t.ok(w > 400 && w <= 641, 'the bar is as wide as a bar wants to be', w);
    await t.press('#playerwrap .m-vout');
    t.eq(await t.see(() => document.documentElement.classList.contains('m-vfullon')), false, 'and it closes');
  });

page('a video whose file has gone', {scene: 'videos-film/gone', open: true, refusals: [/waveform\.json$/]}, async t => {
  t.has(await t.text('#novid'), 'the film (or sound) that belongs to this video is not here any more', 'it is said');
  t.ok(await t.shown('#novid .novid-again'), 'and it can be sent again');
  await readable(t);
  await t.page.setInputFiles('#novid input[type=file]', t.notes['lesson.mp3']); await t.settle();
  t.eq([await is(t), (await t.later('what is on the disk')).filter(f => /media/.test(f)).map(f => f.split('/').pop())], [SOUND, ['media.mp3']], 'a sound sent in its place: the page opens again on it');
  await t.later('its file goes');
  await t.reload();
  const b = await t.box('#vid');
  t.eq([await t.shown('#novid .novid-again'), await t.see(() => document.documentElement.dataset.kind), b.h < 190], [true, 'audio', true], 'a sound whose file goes: offered again, in a box as low as a bar');
});

page('a sound this browser cannot play', {scene: 'videos-film/cannot play', open: true, refusals: [/film\/wave$/, /waveform\.json$/], expect: [/media|source|decode|demux|codec/i]}, async t => {
  t.has(await t.text('#novid'), /this browser cannot play that sound.*where ffmpeg is installed.*transcript below still works/s, 'said, with what can be done');
  t.eq([await t.shown('#novid'), (await is(t)).kind, await t.count('#sndbar')], [true, 'audio', 1], 'in the bar\'s own place');
});

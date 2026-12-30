// SPDX-License-Identifier: GPL-3.0-or-later
/* HEARD IN THE BROWSER: the sound of a video really playing, and a file sent over a slow connection.  How the pages look and what each
   press does: page/videos-film.mjs. */
import { journey } from '../journey.mjs';

const td = new TextDecoder();
const ff = async (...args) => { const r = await new Deno.Command('ffmpeg', {args: ['-y', '-loglevel', 'error', ...args], stderr: 'piped'}).output(); if (!r.success) throw Error(td.decode(r.stderr)); };
const install = {harness: 'tests/cardkit_harness.py', args: ['serve', '{tree}', '{port}'], ready: '/youtube/', build: async tree => {
  for (const d of ['in', 'root/youtube/videos', 'root/books', 'library', 'exercises', 'anki']) await Deno.mkdir(`${tree}/${d}`, {recursive: true});
  for (const l of ['lib', 'youtube/lib']) await Deno.symlink(`${Deno.cwd()}/${l}`, `${tree}/root/${l}`);
  await ff('-f', 'lavfi', '-i', 'sine=frequency=220:duration=44', '-b:a', '48k', tree + '/in/lesson.mp3');
  await ff('-i', tree + '/in/lesson.mp3', '-b:a', '32k', tree + '/in/radio.wma');
  await ff('-f', 'lavfi', '-i', 'sine=frequency=300:duration=300:sample_rate=22050', tree + '/in/long.wav');
}};
const waits = t => { try { return [...Deno.readDirSync(t.srv.tree + '/root/youtube/videos/.incoming')].flatMap(d => [...Deno.readDirSync(`${t.srv.tree}/root/youtube/videos/.incoming/${d.name}`)].map(f => f.name)); } catch (_) { return []; } };
const video = async (t, name, id) => (await t.post('/youtube/api/local', {path: `${t.srv.tree}/in/${name}`, id, title: id, lang: 'en', gloss: 'en', transcript: await Deno.readTextFile('tests/fixtures/videos/english/eN5wX7zA9bC/transcript.txt')})).id;
const film = t => t.page.evaluate(() => { const f = document.querySelector('#film'); return {on: !f.paused, at: f.currentTime, wrong: !!f.error}; });
const plays = (t, from) => t.until('it is heard', async () => { const f = await film(t); return f.on && f.at > from; });

journey('a sound is heard, and the words follow it', {install}, async t => {
  const id = await video(t, 'lesson.mp3', 'a-lesson-a1b2c3'), copy = await video(t, 'radio.wma', 'a-radio-a1b2c3');
  await t.open(`/youtube/v/${id}/`);
  await t.press('.seg[data-i="1"] .lab');
  await plays(t, 6.4);
  await t.until('its caption is marked', () => t.page.evaluate(() => (document.querySelector('#segs .seg.on-air') || {dataset: {}}).dataset.i === '1'));
  t.eq((await film(t)).wrong, false, 'the caption said is the one marked');
  await t.page.context().addCookies([{name: 'parseh_mode', value: 'mobile', url: t.base}]);
  await t.page.evaluate(() => localStorage.setItem('parseh_mode', 'mobile'));
  await t.page.setViewportSize({width: 390, height: 844});
  await t.open(`/youtube/v/${copy}/`);
  await t.press('.nc-dock .nc-play');
  await plays(t, 0.4);
  await t.press('.nc-dock .nc-play');
  await t.until('and it stops', async () => !(await film(t)).on);
  t.eq((await film(t)).wrong, false, 'the copy made of a sound no browser plays is heard, from the controls of a hand');
});

journey('a file is sent over a slow connection, and stopped', {install}, async t => {
  await t.open('/youtube/add/?src=film&by=empty');
  await t.page.setInputFiles('#filmsend input[type=file]', t.srv.tree + '/in/long.wav');
  await t.until('it can be sent', () => t.page.evaluate(() => !document.querySelector('#filmsend .filmgo').hidden));
  const cdp = await t.page.context().newCDPSession(t.page), slow = up => cdp.send('Network.emulateNetworkConditions', {offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: up});
  await cdp.send('Network.enable');
  await slow(1024 * 1024);
  await t.press('#filmsend .filmgo');
  await t.until('how far, how fast, how long is left', () => t.page.evaluate(() => /^Sending long\.wav: \d+ % of .* · .*\/s · about .* left$/.test(document.querySelector('#filmsend .filmsay').textContent)));
  const wide = await t.page.evaluate(() => parseFloat(document.querySelector('.filmfill').style.width));
  t.ok(wide > 0 && wide < 100, 'the bar is on its way', wide);
  await t.until('a part of it is on the computer', async () => waits(t).join() === 'long.wav.part');
  await t.page.click('#filmsend .filmstop');
  await t.until('nothing of it is left', async () => !waits(t).length);
  t.has(await t.page.evaluate(() => document.querySelector('#filmsend .filmsay').textContent), /^Stopped/, 'and the page says it was stopped');
});

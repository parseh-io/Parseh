// SPDX-License-Identifier: GPL-3.0-or-later
/* REAL SOUND: ffmpeg and ffprobe themselves on real files, asked through the hub's doors.  What Parseh makes of their answers is
   fn/videos-clips.py's and fn/videos-film.py's.  The tree is tests/cardkit_harness.py's: a narration and a film with a tone of 0.6 s
   at every whole second, silence between. */
import { journey } from '../journey.mjs';

const td = new TextDecoder(), FILM = 'street-market-a1b2c3', BOOK = '/books/english/mini-en/reader/__clip/';
async function run(cmd, ...args) {
  const r = await new Deno.Command(cmd, {args: args.map(String), stdout: 'piped', stderr: 'piped'}).output();
  if (!r.success) throw Error(`${cmd} ${args.join(' ')}: ${td.decode(r.stderr)}`);
  return r.stdout;
}
const ff = (...args) => run('ffmpeg', '-y', '-loglevel', 'error', ...args);
const tone = (secs, hz = 440) => ['-f', 'lavfi', '-i', `sine=frequency=${hz}:duration=${secs}`];
/* A file as it sounds: how long, and the first second it is heard */
async function heard(p, over = 1000) {
  const b = await run('ffmpeg', '-v', 'error', '-i', p, '-ac', 1, '-ar', 44100, '-f', 's16le', '-'), s = new Int16Array(b.slice(0, b.length & ~1).buffer);
  const first = s.findIndex(v => Math.abs(v) > over);
  return {secs: s.length / 44100, from: first < 0 ? null : first / 44100};
}
const near = (a, b, by) => Math.abs(a - b) <= by;
const files = d => { try { return [...Deno.readDirSync(d)].map(f => f.name).sort(); } catch (_) { return []; } };
const install = {harness: 'tests/cardkit_harness.py', build: ['build', '{tree}'], args: ['serve', '{tree}', '{port}'], ready: '/books/'};
/* A door asked with a body as it is -> {status, ...its answer} */
const ask = async (t, path, body) => {
  const raw = body instanceof Uint8Array, r = await fetch(t.base + path, {method: 'POST', body: raw ? body : JSON.stringify(body), headers: {'Content-Type': raw ? 'application/octet-stream' : 'application/json'}});
  return {status: r.status, ...await r.json()};
};

journey('sound: a clip is cut, recorded and drawn by ffmpeg', {install}, async t => {
  const tray = t.srv.tree + '/tray/', tmp = t.srv.tree + '/in';
  await Deno.mkdir(tmp);
  for (const at of [1.02, 3.0, 5.2]) {
    const {clip} = await ask(t, BOOK + 'cut', {narration: 'n1', start: at, end: at + 0.28}), h = await heard(tray + clip.name);
    t.ok(near(h.secs, 0.28, 0.03) && h.from !== null && h.from < 0.012, `cut out of an MP3 at ${at} s, the sound is there from its first moment, and as long as was asked`, h);
  }
  const {clip} = await ask(t, '/youtube/api/clip', {video: FILM, start: 1.5, end: 3}), h = await heard(tray + clip.name);
  t.ok(near(h.secs, 1.5, 0.06) && near(clip.duration, 1.5, 0.06) && h.from !== null && h.from < 0.03, 'cut out of a film: its sound', [clip, h]);
  const tail = await ask(t, BOOK + 'cut', {start: 7.2, end: 9}), was = files(tray), past = await ask(t, BOOK + 'cut', {start: 30, end: 31});
  t.ok(near(tail.clip.duration, 0.8, 0.1), 'an end after the recording\'s: what there is of it', tail);
  t.eq([past.status, past.error, files(tray)], [400, 'there is no sound at 30.00 s: the recording ends before it', was], 'and wholly after it: said, nothing kept');
  const peaks = async (start, end) => (await ask(t, BOOK + 'peaks', {start, end, buckets: 20})).peaks, [loud, both] = [await peaks(1.04, 1.5), await peaks(1, 2)];
  t.ok(loud.length === 20 && loud.every(v => v > 0.5), 'the drawing of a tone is a tone from its first moment', loud);
  t.ok(both.slice(0, 11).every(v => v > 0.5) && both.slice(13).every(v => v < 0.1), 'and silence is drawn as silence', both);

  // a recording made by a browser, whole and with its sound lost
  await ff(...tone(3), '-c:a', 'libopus', tmp + '/rec.webm');
  await ff(...tone(1), tmp + '/rec.wav');
  const webm = await Deno.readFile(tmp + '/rec.webm'), wav = (await Deno.readFile(tmp + '/rec.wav')).slice(0, 44), up = data => ask(t, '/clips/api/upload?kind=audio&hint=said', data);
  new DataView(wav.buffer).setUint32(4, 36, true);
  new DataView(wav.buffer).setUint32(40, 0, true);
  const whole = await up(webm), before = files(tray), lost = [await up(webm.slice(0, 700)), await up(wav)];
  t.ok(near(whole.clip.duration, 3, 0.05) && near((await heard(tray + whole.clip.name)).secs, 3, 0.06), 'a browser\'s recording: kept with all its sound', whole);
  t.eq([lost.map(r => [r.status, r.error]), files(tray)], [Array(2).fill([400, 'the recording holds no sound']), before], 'one that holds none: refused, and nothing is kept');

  // an MP3 whose length ffprobe guesses wrong (27 s of 60): it is cut to its end all the same
  await ff('-f', 'lavfi', '-i', 'anoisesrc=d=5:a=0.6', ...tone(55, 300), '-filter_complex', '[1]volume=0.2[q];[0][q]concat=n=2:v=0:a=1', '-ac', 1, '-c:a', 'libmp3lame', '-q:a', 4, '-write_xing', 0, tmp + '/noxing.mp3');
  const guess = +td.decode(await run('ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', tmp + '/noxing.mp3'));
  t.ok(guess < 38, 'a recording whose length is guessed wrong', guess);
  await ask(t, '/youtube/api/film?name=noxing.mp3&video=' + FILM, await Deno.readFile(tmp + '/noxing.mp3'));
  const late = (await ask(t, '/youtube/api/clip', {video: FILM, start: 40, end: 41})).clip, l = late && await heard(tray + late.name, 500);
  t.ok(l && near(l.secs, 1, 0.06) && l.from !== null, 'is cut past the end that was guessed', [late, l]);
});

journey('sound: what a file is, and a copy that plays', {install}, async t => {
  const tmp = t.srv.tree + '/in', videos = t.srv.tree + '/root/youtube/videos', waits = () => files(videos + '/.incoming');
  await Deno.mkdir(tmp);
  const text = await Deno.readTextFile('tests/fixtures/videos/english/eN5wX7zA9bC/transcript.txt');
  await ff('-f', 'lavfi', '-i', 'color=c=red:size=64x64:duration=1', '-frames:v', 1, tmp + '/cover.png');
  await ff(...tone(2), tmp + '/plain.mp3');
  const make = {                                    // [how ffmpeg makes it, a picture inside, a browser plays it]
    'a.mp3': [tone(2), 0, 1], 'b.m4a': [tone(2), 0, 1], 'c.wav': [tone(2), 0, 1], 'd.ogg': [tone(2), 0, 1], 'e.flac': [tone(2), 0, 1], 'f.opus': [tone(2), 0, 1], 'g.mp4': [tone(2), 0, 1], 'h.webm': [[...tone(2), '-c:a', 'libopus'], 0, 1],
    'cover.mp3': [['-i', tmp + '/plain.mp3', '-i', tmp + '/cover.png', '-map', '0:a', '-map', '1:v', '-c', 'copy', '-id3v2_version', 3, '-disposition:v', 'attached_pic'], 0, 1],
    'i.wma': [tone(2), 0, 0], 'j.aiff': [tone(2), 0, 0], 'k.mkv': [tone(2), 0, 0], 'l.m4a': [[...tone(2), '-c:a', 'alac'], 0, 0],
    'film.mp4': [['-f', 'lavfi', '-i', 'testsrc=duration=2:size=64x64:rate=5', ...tone(2), '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac'], 1, 1]};
  for (const [name, [how, picture, plays]] of Object.entries(make)) {
    await ff(...how, `${tmp}/${name}`);
    const sent = await ask(t, '/youtube/api/film?name=' + name, await Deno.readFile(`${tmp}/${name}`)), ext = name.slice(name.lastIndexOf('.'));
    t.ok(sent.kind === (picture ? 'video' : 'audio') && sent.playable === !!plays && near(sent.seconds, 2, 0.2), `${name}: ${picture ? 'a film' : 'a sound'}${plays ? '' : ' no browser plays'}, and its length`, sent);
    const made = await ask(t, '/youtube/api/local', {path: sent.path, lang: 'en', gloss: 'en', transcript: text, id: 'made-' + name.replace('.', '-') + '-a1b2c3'}), dir = `${videos}/${made.folder}/${made.id}/`;
    t.eq([made.converted, files(dir).filter(f => f.startsWith('media')).length, waits()], [!plays, plays ? 1 : 2, []], `${name}: ${plays ? 'kept as it is' : 'a copy beside it'}, and nothing waits any more`);
    if (plays) continue;
    const codec = td.decode(await run('ffprobe', '-v', 'error', '-show_entries', 'stream=codec_name', '-of', 'csv=p=0', dir + made.film)).trim(), h = await heard(dir + made.film);
    t.ok(/^(mp3|aac|pcm_s16le)$/.test(codec) && near(h.secs, 2, 0.1) && h.from < 0.1 && files(dir).includes('media-orig' + ext), `${name}: the copy is a sound every browser plays, whole`, [codec, h]);
  }
  const junk = await ask(t, '/youtube/api/film?name=junk.mp3', new Uint8Array(4000).map((_, i) => i * 7919 % 251));
  t.eq([junk.status, /not a video or a sound ffmpeg can read/.test(junk.error), waits()], [400, true, []], 'what is no sound whatever its name: refused, and nothing is kept');
  const wave = await ask(t, '/youtube/api/film/wave', {video: FILM, buckets: 400}), at = s => wave.peaks[Math.round(s * wave.rate)];
  t.ok(near(wave.seconds, 8, 0.2) && [1.3, 3.3, 6.3].every(s => at(s) > 0.5) && [0.5, 2.8, 5.8].every(s => at(s) < 0.1), 'the bar of a sound rises where it sounds, and nowhere else', [wave.rate, wave.peaks]);

  // the connection lost in the middle
  const {port} = new URL(t.base), c = await Deno.connect({hostname: '127.0.0.1', port: +port}), send = b => c.write(b);
  await send(new TextEncoder().encode(`POST /youtube/api/film?name=half.mp3 HTTP/1.1\r\nHost: 127.0.0.1:${port}\r\nContent-Type: application/octet-stream\r\nContent-Length: 90000\r\n\r\n`));
  await send(new Uint8Array(40000));
  await t.until('half of it is being written', async () => waits().length === 1);
  c.close();
  await t.until('the half is gone', async () => waits().length === 0);
});

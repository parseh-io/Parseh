// SPDX-License-Identifier: GPL-3.0-or-later
/* A FILM WATCHED FROM THE COMPUTER, WHICH STOPS IN THE MIDDLE: a real browser playing it by ranges, through the device's own server, from another
   Parseh over the network; the computer stopped (its port open, nothing answered) and let go again.  What the cover says in each case, and the
   film fetched instead: page/sync-holds-media.mjs. */
import { journey } from '../journey.mjs';

const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const FILL = `import json, math, pathlib, shutil, struct, sys, wave
device, desk = (pathlib.Path(p) / "root/youtube/videos/english" for p in sys.argv[1:3])
seeded, far = next(p for p in sorted(device.iterdir()) if p.is_dir()), desk / "far-market-c0ffee"
shutil.copytree(seeded, far, ignore=shutil.ignore_patterns("media.*"))
m = json.loads((far / "video.json").read_text())
m.update(id=far.name, title="Far market", kind="audio")
(far / "video.json").write_text(json.dumps(m))
second = b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * i / 16000))) for i in range(16000))
with wave.open(str(far / "media.wav"), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(second * 1250)
`;

journey('sync: a film watched from a computer that stops in the middle', {install: 'app', form: 'phone', device: async () => ({partner: true, limits: true})}, async t => {
  const {dev, page} = t, post = async (path, body) => (await dev.devicePost(path, body || {})).body;
  const D = dev.run + '/device/', at = 'root/youtube/videos/english/far-market-c0ffee/';
  const r = await new Deno.Command(PY, {args: ['-c', FILL, D, dev.run + '/partner']}).output();
  if (!r.success) throw Error(new TextDecoder().decode(r.stderr));
  const paired = await dev.pair();
  t.eq([paired.status, paired.body.error || ''], [200, ''], 'the two are paired');
  await post('/settings/api/devices/sync-now');
  const there = p => Deno.stat(p).then(() => true, () => false);
  await t.until('the video here, its film not', () => there(D + at + 'annotations.json'));
  const ranges = [], film = () => page.evaluate(() => { const f = document.getElementById('film'); return {at: f.currentTime, paused: f.paused}; });
  page.on('response', r => { if (r.url().includes('/m/holds/stream/')) ranges.push(r.status()); });
  const cover = () => page.evaluate(() => { const c = document.querySelector('.dk-cover'); return c && !c.hidden ? c.textContent : ''; });
  await page.goto(t.base + '/youtube/v/far-market-c0ffee/');
  await t.until('the cover', async () => /Watch from/.test(await cover()));
  t.has(await cover(), ' · 40 MB', 'the cover says how much the film weighs');
  await page.tap('.dk-cover button:has-text("Watch from")');
  await t.until('it plays', async () => (await film()).at > 1);
  t.ok(ranges.includes(206) && !ranges.some(s => s !== 206 && s !== 200), 'it plays by ranges, through the device’s own server', ranges);
  // on to what has not come yet, with the computer stopped
  dev.partnerAway();
  await page.evaluate(() => { document.getElementById('film').currentTime = 1000; });
  await t.until('the cover says that it cannot be reached', async () => /cannot be reached.*Stopped at/.test(await cover()));
  dev.partnerBack();
  await t.until('and that it is back', async () => /is back.*Go on from/.test(await cover()));
  t.eq((await film()).paused, true, 'nothing plays by itself');
  await page.tap('.dk-cover button:has-text("Go on from")');
  await t.until('the film goes on from where it stopped', async () => { const f = await film(); return !f.paused && f.at > 999.5; });
  t.eq(await there(D + at + 'media.wav'), false, 'and nothing of it was written on the device');
});

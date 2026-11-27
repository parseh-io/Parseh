// SPDX-License-Identifier: GPL-3.0-or-later
// the review's run: the seeded device, a partner holding a book and two videos the device has not, paired, synced
import { device, RUN, sh, pyRun, sleep } from './common.mjs';
try { Deno.statSync(RUN + '/device/seeded.json'); console.log('run exists'); } catch (_) {}
const dev = await device('phone');
const D = dev.run + '/device', Pt = dev.run + '/partner';
try {
  sh(`mkdir -p ${Pt}/root/books/english ${Pt}/root/youtube/videos/english
      [ -d ${Pt}/root/books/english/mini-far ] || cp -r ${D}/root/books/english/mini-en ${Pt}/root/books/english/mini-far
      V=$(ls -d ${D}/root/youtube/videos/english/*/ | head -1)
      [ -d ${Pt}/root/youtube/videos/english/far-market-c0ffee ] || cp -r "$V" ${Pt}/root/youtube/videos/english/far-market-c0ffee
      [ -d ${Pt}/root/youtube/videos/english/far-other-c0ffee ] || cp -r "$V" ${Pt}/root/youtube/videos/english/far-other-c0ffee`);
  pyRun(`import json,sys
b=sys.argv[1]+'/root/books/english/mini-far/book.json'; m=json.load(open(b))
m.update(title='A Book Far Away', title_latin='A Book Far Away', slug='mini-far'); json.dump(m,open(b,'w'))
for vid,t,ch in (('far-market-c0ffee','Far market',None),('far-other-c0ffee','Far other','Another channel far away')):
  v=sys.argv[1]+'/root/youtube/videos/english/'+vid+'/video.json'; m=json.load(open(v)); m.update(id=vid,title=t)
  if ch: m['channel']=ch
  json.dump(m,open(v,'w'))
print(1)`, Pt);
  const st = (await dev.devicePost('/settings/api/devices/state')).body;
  if (!(st.partners || []).length) console.log('pair', (await dev.pair()).status);
  const pid = (await dev.devicePost('/settings/api/devices/state')).body.partners[0].id;
  const t0 = Date.now() / 1000;
  await dev.devicePost('/settings/api/devices/sync-now', {});
  for (let i = 0; i < 200; i++) {
    const s = (await dev.devicePost('/settings/api/devices/overview')).body.status.partners[pid] || {};
    if (s.sent && s.sent.at > t0 && s.state === 'idle') { console.log('synced', JSON.stringify(s.last).slice(0, 200)); break; }
    await sleep(700);
  }
  console.log(JSON.stringify(dev.seeded, null, 1).slice(0, 3000));
} finally { await dev.close(); }

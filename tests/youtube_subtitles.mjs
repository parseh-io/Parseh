// SPDX-License-Identifier: GPL-3.0-or-later
/* YouTube alone is recorded. Both real forms, API, parser and final video use the launcher trees. */
import {startDevice, FORMS} from './lib/applaunch.mjs';
import { assert, failed, done } from './lib/check.mjs';

const vid = 'tua3DdacgOo';
const trackBox = '#youtube-subtitles';
const get = trackBox + ' button', tracks = trackBox + ' select', status = trackBox + ' [role=status]';
const next = '#flow [data-dk=next]';
// the label first, as this suite writes its checks: the toolbox's assert, what was seen shown on a failure
const expect = (label, ok, actual) => assert(ok, label, actual);
async function say(page, includes, timeout = 15000) {
  await page.locator(status).filter({hasText: includes}).waitFor({timeout});
  return await page.locator(status).innerText();
}
async function saidOnDevice(page, paired) {
  for (const [answer, words] of [[{status: 502, contentType: 'application/json', body: JSON.stringify({ok: false, error: 'YouTube did not answer in time. You can try again.'})}, 'did not answer in time'],
                                 [{status: 500, contentType: 'text/html', body: '<html>Internal error</html>'}, 'could not read (HTTP 500)']]) {
    await page.route('**/youtube/api/subtitles', route => route.fulfill(answer));
    await page.locator(get).tap();
    const said = await say(page, words);
    const ways = paired ? /You can paste a transcript, choose a subtitle file or have Desk computer make it\.$/ :
                          /You can paste a transcript or choose a subtitle file\.$/;
    expect('the device says the ways there are (' + (paired ? 'paired' : 'alone') + ', ' + words + ')',
          ways.test(said) && !/Unexpected token|JSON|Failed to fetch/.test(said), said);
    await page.unroute('**/youtube/api/subtitles');
  }
}
async function wordFile(location) {
  const atoms = JSON.parse(await Deno.readTextFile(location + '/wordtimes.json')).atoms;
  expect('on the shelf, exact starts survive', atoms[1].surface === 'my' && atoms[1].start === 6 &&
        atoms[1].time_source === 'youtube', atoms.slice(0, 3).map(w => [w.surface, w.start, w.time_source]));
}

Deno.env.set('TEST_YOUTUBE_CAPTIONS', '1');
const dev = await startDevice({tree: 'empty', partner: true});
try {
  const computer = await dev.browser.newContext({ignoreHTTPSErrors: true, viewport: {width: 1280, height: 860}});
  const desk = await computer.newPage();
  await desk.route(/^https?:\/\/(?!127\.0\.0\.1:|localhost:)/, route => route.abort());
  await desk.goto('https://127.0.0.1:' + dev.partnerPort + '/youtube/add/');
  await desk.locator('[data-src=yt]').click();
  await desk.locator('[data-by=empty]').click();
  await desk.locator('#lang').selectOption('en');
  await desk.locator('#url').fill('https://youtu.be/' + vid);
  await desk.locator(get).click();
  await say(desk, '3 lines');
  const picked = await desk.locator(tracks + ' option').allTextContents();
  expect('computer orders manual and automatic originals', picked.length === 2 && picked[0] === 'English' &&
        picked[1].includes('automatic'), picked);
  expect('one click filled the manual track', (await desk.inputValue('#transcript')).startsWith('0:05.234\nBlack:'), await desk.inputValue('#transcript'));
  await desk.locator(tracks).selectOption('a.en');
  await say(desk, 'with word times');
  await desk.reload();
  await desk.locator('#subedit').click();
  const firstLine = desk.locator('.se-row .se-text').first();
  await firstLine.fill((await firstLine.inputValue()).replace('Hi,', 'Hello,'));
  await desk.locator('.se-foot .se-use').click();
  await desk.locator('.se-box').waitFor({state: 'detached'});
  expect('the transcript editor accepts the fetched track after reload',
        (await desk.inputValue('#transcript')).includes('Hello, my name'), await desk.inputValue('#transcript'));
  await desk.locator('#empty').click();
  await desk.waitForURL('**/v/' + vid + '/');
  await wordFile(dev.run + '/partner/root/youtube/videos/english/' + vid);

  const page = dev.page;
  await dev.open('/m/videos/add/');
  await page.locator('[data-v=youtube]').tap();
  await page.locator('#v-url').fill('https://youtu.be/' + vid);
  await page.locator(next).tap();
  await page.locator('#v-lang').selectOption('en');
  await page.locator(next).tap();
  // Parseh's own faults are said in Parseh's words; with no paired computer, the two ways there are.
  await saidOnDevice(page, false);
  for (const form of Object.keys(FORMS)) {
    await dev.turn(form);
    await page.locator(get).tap();
    await say(page, '3 lines');
    const result = await page.inputValue('#v-tr');
    expect(form + ' fills the manual transcript by touch', result.startsWith('0:05.234\nBlack:'), result.split('\n').slice(0, 2));
    await page.locator(tracks).selectOption('a.en');
    await say(page, 'with word times');
    const auto = await page.inputValue('#v-tr');
    expect(form + ' can choose the automatic track', auto.startsWith('0:05.6\nHi,'), auto.split('\n').slice(0, 2));
  }
  await page.locator('#v-tr').fill((await page.inputValue('#v-tr')).replace('Hi,', 'Hello,'));
  await page.locator(next).tap();
  await page.locator('[data-v=none]').tap();
  await page.locator(next).tap();
  await page.locator('#s-ready.dk-current').waitFor({timeout: 30000});
  await wordFile(dev.tree + '/root/youtube/videos/english/' + vid);

  // Paired, with a computer that can make the transcript now: the sentence names that third way.
  await dev.pair();
  await page.route('**/__jobs/who*', route => route.fulfill({status: 200, contentType: 'application/json',
    body: JSON.stringify({partners: [{name: 'Desk computer', can: true}]})}));
  await page.goto('about:blank');               // a new add: the finished one's draft is not this one's
  for (const k of ['add:video', 'addup:video', 'addtask:video'])
    await fetch(dev.base + '/__drafts/' + encodeURIComponent(k), {method: 'DELETE', headers: {Cookie: 'parseh_app_key=' + dev.key}});
  await dev.open('/m/videos/add/');
  await page.locator('[data-v=youtube]').tap();
  await page.locator('#v-url').fill('https://youtu.be/' + vid);
  await page.locator(next).tap();
  await page.locator('#v-lang').selectOption('en');
  await page.locator(next).tap();
  await page.waitForFunction(() => !document.querySelector('#job-place').hidden &&
    document.querySelector('#job').getAttribute('aria-disabled') === 'false', null, {timeout: 15000});
  await saidOnDevice(page, true);
  await page.unroute('**/__jobs/who*');

  await desk.goto('https://127.0.0.1:' + dev.partnerPort + '/youtube/add/');
  await desk.locator('[data-src=yt]').click();
  await desk.locator('[data-by=empty]').click();
  for (const [id, message] of [['NoCaptions0', 'no original subtitles'], ['Changed0000', 'public player data'],
                                ['Consent0000', 'cookie-consent page']]) {
    await desk.locator('#url').fill(id);
    await desk.locator('#transcript').fill('0:00\nKeep this draft.');
    await desk.locator(get).click();
    const result = await say(desk, message);
    expect('the refusal leaves the paste and file ways open', (await desk.inputValue('#transcript')) === '0:00\nKeep this draft.' &&
          await desk.locator('#subtitle-file').isVisible(), result);
  }
  await desk.locator('#url').fill('TwoScripts0');
  await desk.locator('#lang').selectOption('en');
  await desk.locator(get).click();
  await say(desk, 'Choose a track to use');
  expect('no matching language leaves the draft until a track is chosen',
        (await desk.inputValue('#transcript')) === '0:00\nKeep this draft.', await desk.inputValue('#transcript'));
  for (const [lang, text] of [['fa', 'کتاب من'], ['ja', '日本語の字幕']]) {
    await desk.locator('#lang').selectOption(lang);
    await desk.locator(get).click();
    await say(desk, '1 line');
    expect(lang + ' original track is first and its script intact', (await desk.inputValue('#transcript')) === '0:00.501\n' + text + '\n' &&
          (await desk.locator(tracks + ' option').first().getAttribute('value')) === '.' + lang, await desk.inputValue('#transcript'));
  }
  // A Parseh that never answers: the page's own deadline ends the wait in its own words.
  await desk.locator('#url').fill('https://youtu.be/' + vid);
  await desk.route('**/youtube/api/subtitles', () => {});
  const asked = Date.now();
  await desk.locator(get).click();
  const late = await say(desk, 'did not answer within 30 seconds', 45000);
  expect('a silent Parseh is a verdict at 30 s, the button free again', Date.now() - asked < 40000 &&
        late.endsWith('You can paste a transcript or choose a subtitle file.') && await desk.locator(get).isEnabled(), late);
  await computer.close();
} catch (e) {
  failed(String(e.stack || e));
} finally {
  await dev.close();
  Deno.env.delete('TEST_YOUTUBE_CAPTIONS');
}
done();

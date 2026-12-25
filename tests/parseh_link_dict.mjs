// SPDX-License-Identifier: GPL-3.0-or-later
// THE PARSEH LINK EXTENSION'S DICTIONARY TAB (extensions/parseh-link, a0.8.7), in a real Firefox, against
// stand-in pages.
//   deno run --cached-only --allow-all tests/parseh_link_dict.mjs
//   (Firefox and geckodriver: tests/lib/firefox_webdriver.mjs says where they are looked for)
//
// The extension, as it is in the folder (its own manifest, matches and table: no test build), is installed
// as a temporary add-on in a fresh profile. A stand-in server speaks https for the site's own name,
// dehkhoda.ut.ac.ir, with a certificate of its own, and serves the pages of tests/fixtures/dehkhoda (the
// site's structure, invented content). A stand-in Parseh page on 127.0.0.1 speaks the protocol and records
// what it hears. Every request the stand-in site receives is logged.
//
// NOTHING REACHES THE REAL SITE, and the drive FAILS CLOSED. In this order:
//   1. THE LOCK. Firefox's every https and http request goes to a proxy here (network.proxy.*). It opens a
//      tunnel only to the stand-in, only for dehkhoda.ut.ac.ir:443 and the canary's name, refuses everything
//      else, and connects to nothing outside this machine. The site's name is also answered by this machine
//      (network.dns.localDomains): with the lock gone, a request for it goes to 127.0.0.1:443, where nothing
//      listens.
//   2. CANARY 1, before anything else is loaded: https://canary.parseh.invalid/<path with this run's token>.
//      .invalid is answered nowhere on the internet, so only the lock can bring the stand-in's page with the
//      token. Anything else stops the drive with "FAIL CLOSED", and nothing more is loaded.
//   3. CANARY 2: the same on the site's own name. Only then is the extension installed, and only then is an
//      entry address ever loaded.
//   PARSEH_DICT_DRIVE_LOCK_OFF=1 leaves the lock out, to show that the drive then stops at canary 1.
// The certificate is NOT a lock. WebDriver's acceptInsecureCerts (tests/lib/firefox_webdriver.mjs, shared with
// the YouTube drive tests/parseh_link.mjs) accepts this run's self-signed certificate. It would accept the
// real site's valid certificate all the same, so it can never keep a request from the real site; the
// proxy and the canaries do. The YouTube drive has the same certificate setting, and only
// network.dns.localDomains for www.youtube.com, with the stand-in's port in every address.
// Held:
//   a) the hello says which dictionary sites it reads (dehkhoda), and that it may;
//   b) a lookup with no press on the page is refused, and opens nothing;
//   c) a press opens the one page asked, in a new tab, which is read once: an entry, several, a long one,
//      none, each as the page has it, with the page's address and the time; one request a press;
//   d) a browser check is waited on and said; the person passing it (in that tab) gives the reading, which
//      carries no cookie or pass;
//   e) the tab, once read, is never read again: the person going to another word in it gives nothing; nor
//      is a Dehkhoda tab the person opened; a newer press forgets the older tab ("replaced"); a closed tab
//      is said ("closed");
//   f) nothing is written to the dictionary's page; every request the site saw was a tab loading a page.
import {launch} from './lib/firefox_webdriver.mjs';
import { assert, done, failed as fail, sleep } from './lib/check.mjs';

const root = await Deno.realPath(new URL('..', import.meta.url));
const EXT = `${root}/extensions/parseh-link`;
const FIX = `${root}/tests/fixtures/dehkhoda`;
const marks = t => (t.match(/\|\|/g) || []).length;

// under TMPDIR, as tests/parseh_link.mjs (a lane's own cache is not a suite's)
const WORK = await Deno.makeTempDir({prefix: 'parseh-link-dict-'});
const HOST = 'dehkhoda.ut.ac.ir';
// FAIL CLOSED: a name that exists nowhere (.invalid is never answered on the internet), and a token of this run
const CANARY_HOST = 'canary.parseh.invalid';
const TOKEN = crypto.randomUUID();
const CANARY_PATH = `/__parseh-standin-canary/${TOKEN}`;

async function siteCert(dir, name) {
  const key = `${dir}/site.key`, crt = `${dir}/site.crt`;
  const r = await new Deno.Command('openssl', {args: ['req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', key,
    '-out', crt, '-days', '2', '-subj', `/CN=${name}`, '-addext', `subjectAltName=DNS:${name},DNS:${CANARY_HOST}`],
    stdout: 'null', stderr: 'piped'}).output();
  if (!r.success) throw Error('openssl: ' + new TextDecoder().decode(r.stderr));
  return {key: await Deno.readTextFile(key), cert: await Deno.readTextFile(crt)};
}
const {key, cert} = await siteCert(WORK, HOST);

// the words of the stand-in, and the page each is
const W = {entry: 'بلو', several: 'نوا', long: 'گزاردن', none: 'قژمپل', passed: 'آزمون', check: 'چالش', other: 'دیگر'};
const PAGE_OF = {[W.entry]: 'entry', [W.several]: 'several', [W.long]: 'long', [W.none]: 'none', [W.other]: 'entry'};
const pages = {};
for (const n of ['entry', 'several', 'long', 'none', 'challenge']) pages[n] = await Deno.readTextFile(`${FIX}/${n}.html`);
// a recorder added to every page served: what changes in the page once it has loaded is counted (the
// parser's own additions before that are not the extension's)
const RECORD = `<script>window.__mut = []; window.__on = false; addEventListener('load', function () { setTimeout(function () { window.__mut = []; window.__on = true; }, 0); });
  new MutationObserver(function (l) { l.forEach(function (m) {
  window.__mut.push(m.type + ' ' + (m.attributeName || '') + ' ' + m.target.nodeName); }); })
  .observe(document, {subtree: true, childList: true, attributes: true, characterData: true});</script>`;
const LOG = [];
const CANARY = [];
const site = Deno.serve({hostname: '127.0.0.1', port: 0, cert, key, onListen() {}}, req => {
  const u = new URL(req.url);
  if (u.pathname === CANARY_PATH) {
    CANARY.push(req.headers.get('host') || '');
    return new Response(`<!doctype html><title>canary</title><link rel="icon" href="data:,"><p id="canary">${TOKEN}</p>`, {headers: {'content-type': 'text/html'}});
  }
  const cookie = req.headers.get('cookie') || '';
  LOG.push({path: decodeURIComponent(u.pathname), dest: req.headers.get('sec-fetch-dest') || '', cookie});
  const m = /^\/en\/dictionary\/([^/]+)$/.exec(u.pathname);
  if (!m) return new Response('', {status: 404});
  const w = decodeURIComponent(m[1]);
  let name = PAGE_OF[w];
  if (w === W.passed) name = cookie.includes('standin_pass=') ? 'long' : 'challenge';
  if (w === W.check) name = 'challenge';
  if (!name) name = 'none';
  const html = pages[name].replaceAll('{{WORD}}', w).replace('</body>', RECORD + '</body>');
  return new Response(html, {headers: {'content-type': 'text/html; charset=utf-8'}});
});
const SITE_PORT = site.addr.port;
const asked = w => `https://${HOST}/en/dictionary/${encodeURIComponent(w)}`;

// Parseh's stand-in: a page with a button a person presses for each word
const DOOR = `<!doctype html><html><head><meta charset="utf-8"><title>door</title><script>
window.__got = [];
addEventListener('message', function (e) {
  if (e.source === window && e.data && e.data.from === 'parseh-link') window.__got.push(e.data);
});
window.__send = function (m) { m.to = 'parseh-link'; postMessage(m, location.origin); };
window.__n = 0;
window.__look = function (w) { var id = 'q' + (++window.__n); window.__send({kind: 'lookup', site: 'dehkhoda', word: w, id: id}); return id; };
window.__send({kind: 'ask'});
</script></head><body>
<input id="word"><button id="look" type="button" onclick="window.__last = window.__look(document.getElementById('word').value)">Look it up</button>
</body></html>`;
const door = Deno.serve({hostname: '127.0.0.1', port: 0, onListen() {}}, () => new Response(DOOR, {headers: {'content-type': 'text/html'}}));
const P = door.addr.port;

// THE LOCK: every https and http request of this Firefox goes to this proxy, which connects only to the
// stand-in, and only for the site's name and the canary's; it refuses everything else and never connects
// anywhere outside this machine. Loopback addresses (the stand-in Parseh page, geckodriver) are never proxied.
const PROXIED = [], REFUSED = [];
const ALLOWED = [`${HOST}:443`, `${CANARY_HOST}:443`];
const proxy = Deno.listen({hostname: '127.0.0.1', port: 0});
(async () => {
  for await (const conn of proxy) (async () => {
    const buf = new Uint8Array(8192);
    let head = '';
    try {
      while (!head.includes('\r\n\r\n')) {
        const n = await conn.read(buf);
        if (n === null) { conn.close(); return; }
        head += new TextDecoder().decode(buf.subarray(0, n));
        if (head.length > 16384) break;
      }
      const m = /^CONNECT (\S+) HTTP\/1\.[01]\r\n/.exec(head);
      if (!m || !ALLOWED.includes(m[1])) {
        REFUSED.push(head.split('\r\n')[0]);
        await conn.write(new TextEncoder().encode('HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n'));
        conn.close();
        return;
      }
      PROXIED.push(m[1]);
      const up = await Deno.connect({hostname: '127.0.0.1', port: SITE_PORT});
      await conn.write(new TextEncoder().encode('HTTP/1.1 200 Connection Established\r\n\r\n'));
      await Promise.allSettled([conn.readable.pipeTo(up.writable), up.readable.pipeTo(conn.writable)]);
    } catch (_) {
      try { conn.close(); } catch (_) {}
    }
  })();
})();
const LOCK_OFF = Deno.env.get('PARSEH_DICT_DRIVE_LOCK_OFF') === '1';   // only to show that the drive then stops
const PREFS = {
  // the site's name answered by this machine: with the lock off, a request for it goes to 127.0.0.1:443,
  // where nothing listens
  'network.dns.localDomains': `www.youtube.com,parseh.example,${HOST}`
};
if (!LOCK_OFF) Object.assign(PREFS, {
  'network.proxy.type': 1,
  'network.proxy.share_proxy_settings': false,
  'network.proxy.ssl': '127.0.0.1', 'network.proxy.ssl_port': proxy.addr.port,
  'network.proxy.http': '127.0.0.1', 'network.proxy.http_port': proxy.addr.port
});
const ff = await launch({work: WORK, prefs: PREFS}).catch(async e => {
  await Deno.remove(WORK, {recursive: true}).catch(() => {});
  throw e;
});
const got = kind => ff.js(`var k = arguments[0]; return window.__got.filter(function (m) { return m.kind === k; });`, kind);
const forId = (kind, id) => ff.waitFor(`var k = arguments[0], i = arguments[1];
  var x = window.__got.filter(function (m) { return m.kind === k && m.id === i; }); return x.length ? x[0] : null;`,
  `${kind} for ${id}`, 15000, kind, id);
const siteLog = () => LOG.filter(l => l.path.startsWith('/en/'));
async function press(word) {
  await ff.js(`document.getElementById('word').value = arguments[0];`, word);
  await ff.click('#look');
  return await ff.js(`return window.__last;`);
}
async function newHandle(before) {
  for (let k = 0; k < 80; k++) {
    const h = (await ff.handles()).find(x => !before.includes(x));
    if (h) return h;
    await sleep(100);
  }
  return null;
}

// THE CANARIES, before anything else is loaded: the page at `url` must be the stand-in's, with this run's
// token; anything else (an error page, another server, no answer) stops the whole drive here
async function canary(url, what) {
  try { await ff.go(url); } catch (e) { /* an error page: checked below */ }
  let body = '';
  try { body = await ff.js(`var c = document.getElementById('canary'); return c ? c.textContent : '';`); } catch (e) {}
  if (body !== TOKEN)
    throw new Error(`FAIL CLOSED: ${what} was not answered by the stand-in (${url}); nothing else is loaded`);
  assert(body === TOKEN, what + ' answered by the stand-in, with this run\'s token');
}

try {
  console.log('0) fail closed: the canaries');
  await canary(`https://${CANARY_HOST}${CANARY_PATH}`, 'the lock: a name that exists nowhere');
  await canary(`https://${HOST}${CANARY_PATH}`, 'the site\'s own name');
  await ff.go('about:blank');
  await ff.install(EXT);
  console.log('a) the hello');
  await ff.go(`http://127.0.0.1:${P}/door`);
  const doorTab = await ff.handle();
  const hello = await ff.waitFor(`var h = window.__got.filter(function (m) { return m.kind === 'hello'; }); return h.length ? h[h.length - 1] : null;`, 'the hello');
  assert(hello.version === JSON.parse(await Deno.readTextFile(`${EXT}/manifest.json`)).version, 'the hello carries the version');
  assert(hello.dict && hello.dict.v === 1 && JSON.stringify(hello.dict.sites) === '["dehkhoda"]', 'and the dictionary sites it reads: ' + JSON.stringify(hello.dict));
  assert(hello.dict.access === true, 'and that it may read them');
  assert(hello.access === true, 'YouTube\'s access is said as before');

  console.log('b) no press, no page');
  let before = await ff.handles();
  await ff.js(`window.__look(arguments[0]);`, W.entry);
  const refused = await forId('dict-refused', 'q1');
  assert(refused.why === 'press', 'a lookup with no press on the page is refused: "press"');
  await sleep(800);   // a refused lookup that opened a tab anyway would have opened it by then
  assert((await ff.handles()).length === before.length, 'and no tab is opened');
  assert(siteLog().length === 0, 'and the site is asked nothing');

  console.log('c) one press, one page, one reading');
  let id = await press(W.entry);
  const opened = await forId('dict-opened', id);
  assert(opened.url === asked(W.entry), 'a press opens the word\'s page: ' + opened.url);
  const tab1 = await newHandle(before);
  assert(tab1, 'in a new tab');
  let res = await forId('dict-result', id);
  let cap = res.capture;
  assert(JSON.stringify(Object.keys(cap)) === '["state","source","word","url","content"]', 'the seam\'s one shape');
  assert(cap.state === 'entry' && cap.source === 'dehkhoda' && cap.word === W.entry, 'read: an entry, the site, the word');
  assert(cap.url === asked(W.entry), 'with the page\'s address');
  assert(Math.abs(Date.parse(res.at) - Date.now()) < 60000, 'and the time: ' + res.at);
  assert(cap.content.blocks.length === 1 && cap.content.blocks[0].headword === W.entry && cap.content.blocks[0].key === '700001' &&
         marks(cap.content.blocks[0].body) === 1, 'one entry, its key, its headword and its body with its one ||');
  assert(cap.content.summary.shown === 1 && res.text.includes('Showing 1-1 of 1'), 'its summary, and the text beside it');
  assert(!/Footer|Courses|Definition of|href|https?:\/\/[^"]*\/en\/page/.test(JSON.stringify(cap.content) + res.text),
         'nothing outside the container, no link');
  assert(siteLog().length === 1 && siteLog()[0].path === `/en/dictionary/${W.entry}` && siteLog()[0].dest === 'document',
         'the site saw one request: the tab loading that page');
  await ff.to(tab1);
  assert(await ff.js(`return location.href;`) === asked(W.entry), 'the tab shows that page');
  const mut = await ff.js(`return window.__on ? window.__mut : null;`);
  assert(Array.isArray(mut) && mut.length === 0, 'and the extension wrote nothing to it ' + JSON.stringify(mut));
  const results = async () => { await ff.to(doorTab); return (await got('dict-result')).length; };

  console.log('e) a tab once read is never read again; a tab the person opened is never read');
  // the person, in that tab, goes to another word's page (as by a link on it)
  await ff.go(asked(W.other));
  await ff.waitFor(`return document.querySelector('.word-wrapper');`, 'the other word\'s page');
  await sleep(1500);   // a reading comes within a few hundred ms of a page loaded: none by 1.5 s is "gives nothing"
  assert(await results() === 1, 'the person going to another word in the read tab gives nothing');
  before = await ff.handles();
  const own = await ff.newTab();
  await ff.to(own);
  await ff.go(asked(W.several));
  await ff.waitFor(`return document.querySelectorAll('.word-wrapper').length === 3;`, 'the person\'s own Dehkhoda tab');
  await sleep(1500);   // a reading comes within a few hundred ms of a page loaded: none by 1.5 s is "never read"
  assert(await results() === 1, 'a Dehkhoda tab the person opened is never read');
  await ff.to(own); await ff.closeTab();
  await ff.to(tab1); await ff.closeTab();
  await ff.to(doorTab);
  const n0 = siteLog().length;

  console.log('c) several entries, a long one, none');
  for (const [w, check] of [
    [W.several, c => c.state === 'entry' && c.content.blocks.length === 3 && marks(c.content.blocks[1].body) === 2],
    [W.long, c => c.state === 'entry' && marks(c.content.blocks[0].body) === 12 &&
                  c.content.blocks[0].body.includes('باد آمد و برگ زرد بگذشت')],
    [W.none, c => c.state === 'absent' && c.content === null]]) {
    before = await ff.handles();
    id = await press(w);
    res = await forId('dict-result', id);
    assert(check(res.capture), `${w}: read as the page has it (${res.capture.state}, ${res.capture.content ? res.capture.content.blocks.length + ' blocks' : 'no content'})`);
    const t = await newHandle(before);
    await ff.to(t); await ff.closeTab(); await ff.to(doorTab);
  }
  assert(siteLog().length === n0 + 3, 'one request a press: ' + (siteLog().length - n0));

  console.log('d) a browser check, passed by the person');
  before = await ff.handles();
  id = await press(W.passed);
  const waiting = await forId('dict-waiting', id);
  assert(waiting.why === 'check', 'the check is said: "check"');
  assert(!(await got('dict-result')).some(r => r.id === id), 'and nothing is read from it');
  const tc = await newHandle(before);
  await ff.to(tc);
  await ff.waitFor(`return document.getElementById('pass');`, 'the check page');
  await ff.click('#pass');
  await ff.to(doorTab);
  res = await forId('dict-result', id);
  assert(res.capture.state === 'entry' && marks(res.capture.content.blocks[0].body) === 12, 'past the check, the page is read');
  assert(!JSON.stringify(res).includes('secret-pass-value') && !/cookie|standin_pass/i.test(JSON.stringify(res)),
         'the reading carries no cookie and no pass');
  const passLog = siteLog().filter(l => l.path === `/en/dictionary/${W.passed}`);
  assert(passLog.length === 2 && !passLog[0].cookie && passLog[1].cookie.includes('standin_pass='),
         'the site saw the tab load, and load again after the person\'s pass (its own cookie, sent by the browser)');
  await ff.to(tc); await ff.closeTab(); await ff.to(doorTab);

  console.log('e) a newer press, a closed tab');
  before = await ff.handles();
  const idA = await press(W.check);
  await forId('dict-waiting', idA);
  const tA = await newHandle(before);
  before = await ff.handles();
  const idB = await press(W.entry);
  const lostA = await forId('dict-lost', idA);
  assert(lostA.why === 'replaced', 'a newer press forgets the older tab: "replaced"');
  res = await forId('dict-result', idB);
  assert(res.capture.state === 'entry', 'and the newer one is read');
  const tB = await newHandle(before);
  await ff.to(tB); await ff.closeTab();
  // the forgotten tab, passed now, is not read
  await ff.to(tA);
  assert(await ff.js(`return location.href;`) === asked(W.check), 'the forgotten tab still shows its check');
  await ff.to(tA); await ff.closeTab(); await ff.to(doorTab);
  await sleep(500);   // a reading of the forgotten tab, were there one, would have come by then
  assert(!(await got('dict-result')).some(r => r.id === idA), 'the forgotten tab is never read');
  before = await ff.handles();
  const idC = await press(W.check);
  await forId('dict-waiting', idC);
  const tC = await newHandle(before);
  await ff.to(tC); await ff.closeTab(); await ff.to(doorTab);
  const lostC = await forId('dict-lost', idC);
  assert(lostC.why === 'closed', 'the tab closed before a reading: "closed"');

  console.log('f) the requests');
  assert(LOG.every(l => l.dest === 'document'), 'every request the site saw was a tab loading a page: ' +
         JSON.stringify([...new Set(LOG.map(l => l.dest))]));
  assert(LOG.every(l => l.path.startsWith('/en/dictionary/')), 'and only word pages: nothing followed, nothing else asked');
  assert(CANARY.length === 2, 'the canaries were asked twice, by the drive itself, before anything else');
  assert(PROXIED.every(t => ALLOWED.includes(t)), 'every connection went to the stand-in, through the lock');
  console.log('  (refused by the lock, never connected anywhere: ' + (REFUSED.length ? JSON.stringify([...new Set(REFUSED)]) : 'none') + ')');
} catch (e) {
  fail(e.message);
  console.error('site log:', JSON.stringify(LOG));
  try { await ff.to((await ff.handles())[0]); console.error('door got:', JSON.stringify(await ff.js('return window.__got;'))); } catch (_) {}
} finally {
  await ff.quit();
  try { proxy.close(); } catch (_) {}
  await site.shutdown();
  await door.shutdown();
  await Deno.remove(WORK, {recursive: true}).catch(() => {});
}
done();

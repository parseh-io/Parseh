// SPDX-License-Identifier: GPL-3.0-or-later
/* Android's published-release findings, exercised on the launcher's keyed server and touch page.
   Delay two real responses to reproduce the ordering of the system picker and the WebView resume. */
import {startDevice, ROOT} from './lib/applaunch.mjs';

const dev = await startDevice({tree: 'seeded', headless: true});
const p = dev.page;
const results = [];
function check(label, ok, observed) {
  console.log((ok ? 'ok ' : 'FAIL ') + label, observed);
  results.push(ok);
}
async function holdResponse(pattern, method) {
  const ready = Promise.withResolvers(), resume = Promise.withResolvers();
  await p.route(pattern, async route => {
    if (route.request().method() !== method) return route.continue();
    const response = await route.fetch();
    ready.resolve();
    await resume.promise;
    await route.fulfill({response});
  });
  const timeout = setTimeout(() => ready.reject(Error('No ' + method + ' response for ' + pattern)), 15000);
  return {ready: ready.promise.finally(() => clearTimeout(timeout)), release: () => resume.resolve()};
}
async function picker() {
  await dev.open('/m/docs/add/');
  await p.locator('[data-v=file]').tap();
  await p.locator('#choose-files').waitFor({state: 'visible'});
  await dev.background();
  const draft = await holdResponse('**/__drafts/add%3Adoc', 'GET');
  const upload = await holdResponse('**/studio/api/docs', 'POST');
  await dev.resume();
  await draft.ready;
  const path = dev.run + '/lesson.md';
  await Deno.writeTextFile(path, 'A lesson without a header');
  dev.queueFiles([path]);
  const errors = [];
  p.on('pageerror', e => errors.push(e.message));
  await p.locator('#choose-files').tap();
  await upload.ready;
  console.log('during upload:', await p.locator('#files').innerText());
  const read = p.waitForResponse(r => r.request().method() === 'GET' && r.url().endsWith('/__drafts/add%3Adoc'));
  draft.release();
  await read;
  await p.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
  const row = await p.locator('#files').innerText();
  upload.release();
  await p.locator('#files .dk-btn').first().waitFor({timeout: 2500}).catch(() => {});
  const after = await p.locator('#files').innerText();
  check('a picked Markdown file survives the draft read and can supply its header', row.includes('lesson.md') &&
        after.includes('Its header') && !errors.length, {after, errors});
  await p.unrouteAll({behavior: 'wait'});
}
async function freshAdd(kind) {
  // a flow opened with no draft of an earlier check in it
  await dev.open('/m/' + kind + 's/add/');
  await p.evaluate(k => fetch('/__drafts/' + encodeURIComponent('add:' + k), {method: 'DELETE'}), kind);
  await dev.open('/m/' + kind + 's/add/');
}
async function killedUpload() {
  // Android kills the WebView while the picked file is on its way to the studio: the saved copy says "adding…", and
  // the page opened again must offer that row a way on (choose it again, or skip it), never a dead button.
  await freshAdd('doc');
  await p.locator('[data-v=file]').tap();
  await p.locator('#choose-files').waitFor({state: 'visible'});
  const path = dev.run + '/killed.md';
  await Deno.writeTextFile(path, 'A lesson whose upload was killed');
  const hang = Promise.withResolvers();
  await p.route('**/studio/api/docs', route => route.request().method() === 'POST' ? hang.promise.then(() => route.abort().catch(() => {}))
                                                                                    : route.continue());
  const errors = [];
  const onError = e => errors.push(e.message);
  try {
    const saved = p.waitForResponse(r => r.request().method() === 'PUT' && r.url().endsWith('/__drafts/add%3Adoc') &&
                                         (r.request().postData() || '').includes('"sending"'), {timeout: 10000});
    dev.queueFiles([path]);
    await p.locator('#choose-files').tap();
    await saved;
    await p.reload({waitUntil: 'load'});              // the page killed with the upload in flight, opened again
    hang.resolve();
    await p.unrouteAll({behavior: 'ignoreErrors'});
    p.on('pageerror', onError);
    const again = p.getByRole('button', {name: 'Choose killed.md again'});
    await again.waitFor({timeout: 10000}).catch(() => {});
    const row = await p.locator('#files').innerText();
    const can = await again.count() === 1 && await p.getByRole('button', {name: 'Skip killed.md'}).count() === 1;
    let after = '', ready = '';
    if (can) {
      dev.queueFiles([path]);
      await again.tap();
      await p.locator('#files').getByText('Its header…').waitFor({timeout: 15000}).catch(() => {});
      after = await p.locator('#files').innerText();
      if (after.includes('Its header')) {
        await p.locator('#files').getByText('Its header…').tap();
        await p.locator('#fh-title').fill('Killed lesson');
        await p.getByRole('button', {name: 'Add it'}).tap();
        await p.locator('#files').getByText('added').waitFor({timeout: 15000}).catch(() => {});
        after = await p.locator('#files').innerText();
        await p.locator('#flow [data-dk=next]').tap();
        await p.locator('#s-ready.dk-current').waitFor({timeout: 15000}).catch(() => {});
        ready = await p.locator('#r-title').innerText().catch(() => '');
      }
    }
    check('a Markdown file whose upload was killed says so and is chosen again, then added', /did not finish; choose it again/.test(row) &&
          can && /added/.test(after) && /1 document added/.test(ready) && !errors.length, {row, after, ready, errors});
  } finally {
    hang.resolve();
    p.off('pageerror', onError);
    await p.unrouteAll({behavior: 'ignoreErrors'});
  }
}
async function archivePicker(kind, path) {
  await dev.open('/m/' + kind + 's/add/');
  if (kind === 'deck') await p.locator('[data-v=zip]').tap();
  await p.locator('#choose').waitFor();
  await dev.background();
  const draftPath = '/__drafts/add%3A' + kind;
  const draft = await holdResponse('**' + draftPath, 'GET');
  const upload = await holdResponse('**/__add/file?*', 'POST');
  try {
    await dev.resume();
    await draft.ready;
    dev.queueFiles([path]);
    await p.locator('#choose').tap();
    await upload.ready;
    const response = p.waitForResponse(r => r.request().method() === 'GET' && r.url().endsWith(draftPath));
    draft.release();
    await response;
    await p.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
    const chosen = await p.locator('#picked').innerText();
    upload.release();
    await p.locator('#s-what.dk-current').waitFor();
    const title = await p.locator('#w-title').innerText();
    check(kind + ' archive survives the older draft and reaches its preview', chosen.includes(path.split('/').pop()) &&
          !!title.trim(), {chosen, title});
  } finally {
    draft.release();
    upload.release();
    await p.unrouteAll({behavior: 'wait'});
  }
}
let fixtures = null;
async function pickerFiles() {
  if (fixtures) return fixtures;
  const result = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3',
    {args: [ROOT + '/tests/app_add_fixtures.py', dev.run + '/picker-files']}).output();
  const text = new TextDecoder();
  if (!result.success) throw Error(text.decode(result.stderr));
  return fixtures = JSON.parse(text.decode(result.stdout).trim().split('\n').pop());
}
async function videoPickers() {
  // The video flow's two pickers (a film, a subtitle file), each returning while the resume's draft read is held.
  const files = await pickerFiles();
  const draftPath = '/__drafts/add%3Avideo';
  await freshAdd('video');
  await p.getByRole('radio', {name: /A film or a sound on this device/}).tap();
  await p.locator('#choose-film').waitFor({state: 'visible'});
  async function race(button, path, hold, wait) {
    await dev.background();
    const draft = await holdResponse('**' + draftPath, 'GET');
    const slow = hold && await holdResponse(hold, 'POST');
    try {
      await dev.resume();
      await draft.ready;
      dev.queueFiles([path]);
      await p.locator(button).tap();
      if (slow) await slow.ready;
      if (wait) await wait();
      const response = p.waitForResponse(r => r.request().method() === 'GET' && r.url().endsWith(draftPath));
      draft.release();
      await response;
      await p.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
    } finally {
      draft.release();
      if (slow) slow.release();
      await p.unrouteAll({behavior: 'wait'});
    }
  }
  // a0.7.5 (P4.2): a film is sent in pieces -- begin, then PUT /piece at the offset Parseh has -- and the first request
  // of the send (its begin) is the one held, as the single POST was
  await race('#choose-film', files['clip.wav'], '**/youtube/api/film/begin');
  await p.locator('#film-send .af-sendline').getByText('is in').waitFor({timeout: 15000}).catch(() => {});
  const film = {picked: await p.locator('#film-picked').innerText(), line: await p.locator('#film-send .af-sendline').innerText(),
                kept: await p.evaluate(async () => (await (await fetch('/__drafts/add%3Avideo')).json()).draft?.value?.data?.film?.name)};
  check('a picked film survives the older draft and is copied in', film.picked.includes('clip.wav') && /is in/.test(film.line) &&
        film.kept === 'clip.wav', film);
  await p.locator('#s-lang.dk-current').waitFor({timeout: 5000});
  await p.locator('#flow [data-dk=next]').tap();
  await p.locator('#s-tr.dk-current').waitFor({timeout: 10000});
  const srt = await Deno.readTextFile(files['sub.srt']);
  const firstLine = srt.split('\n').find(l => /[A-Za-z]{3}/.test(l)).slice(0, 30);
  // the subtitle file read slowly (a large file from a content provider): the draft read answers before its text
  await p.evaluate(() => {
    const read = Blob.prototype.text;
    window.__textHeld = Promise.withResolvers();
    Blob.prototype.text = function () { return window.__textHeld.promise.then(() => read.call(this)); };
  });
  await race('#choose-srt', files['sub.srt'], null, async () => {
    await p.waitForTimeout(50);
  });
  await p.evaluate(() => window.__textHeld.resolve());
  await p.waitForFunction(t => document.querySelector('#v-tr').value.includes(t), firstLine, {timeout: 5000}).catch(() => {});
  const tr = {field: (await p.locator('#v-tr').inputValue()).slice(0, 80), step: await p.locator('#flow > .dk-current').getAttribute('id'),
              film: await p.locator('#film-picked').innerText()};
  await p.evaluate(() => new Promise(r => setTimeout(r, 1200)));      // its save
  tr.kept = await p.evaluate(async () => ((await (await fetch('/__drafts/add%3Avideo')).json()).draft?.value?.fields?.['v-tr'] || '').slice(0, 80));
  check('a picked subtitle file survives the older draft and fills the transcript', tr.field.includes(firstLine) &&
        tr.kept.includes(firstLine) && tr.step === 's-tr' && tr.film.includes('clip.wav'), tr);
}
async function killedFilm() {
  // a0.7.5 (P4.2): Android kills the WebView while a film is on its way in.  The film goes in pieces, and the pieces
  // already in stay with Parseh: the page opened again says the send did not finish, and the same film chosen again
  // goes on from its last piece -- nothing is sent twice, and the film arrives whole.
  const path = dev.run + '/long-talk.wav';
  const rate = 16000, seconds = 300, n = rate * 2 * seconds;     // 16-bit mono: ~9.6 MB, three pieces and a bit
  const wav = new Uint8Array(44 + n);
  const v = new DataView(wav.buffer);
  const tag = (at, s) => { for (let i = 0; i < 4; i++) wav[at + i] = s.charCodeAt(i); };
  tag(0, 'RIFF'); v.setUint32(4, 36 + n, true); tag(8, 'WAVE'); tag(12, 'fmt '); v.setUint32(16, 16, true);
  v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true);
  v.setUint16(32, 2, true); v.setUint16(34, 16, true); tag(36, 'data'); v.setUint32(40, n, true);
  for (let i = 44; i < wav.length; i += 2) v.setInt16(i, Math.round(3000 * Math.sin(i / 40)), true);
  await Deno.writeFile(path, wav);
  await freshAdd('video');
  await p.getByRole('radio', {name: /A film or a sound on this device/}).tap();
  await p.locator('#choose-film').waitFor({state: 'visible'});
  const puts = [];
  const onRequest = r => { if (r.method() === 'PUT' && r.url().includes('/youtube/api/film/piece')) puts.push(+new URL(r.url()).searchParams.get('offset')); };
  p.on('request', onRequest);
  // the first piece goes in; the second never answers: the page is killed with it in flight
  const cut = Promise.withResolvers();
  await p.route('**/youtube/api/film/piece*', route => {
    if (+new URL(route.request().url()).searchParams.get('offset') === 0) return route.continue();
    cut.resolve();
    return new Promise(() => {});
  });
  let state = {};
  try {
    dev.queueFiles([path]);
    await p.locator('#choose-film').tap();
    await Promise.race([cut.promise, new Promise((_, no) => setTimeout(() => no(Error('the second piece was never sent')), 30000))]);
    const first = await p.evaluate(async () => (await (await fetch('/__drafts/addup%3Avideo')).json()).draft?.value);
    // the page killed with the second piece in flight (its request never reaches Parseh), then opened again; the route
    // is taken away only after, or the held piece would be let through on its way out
    await p.reload({waitUntil: 'load'});
    await p.unrouteAll({behavior: 'ignoreErrors'});
    // the flow opens again at the step it was on (the person went on while the film copied in): back to The film
    for (let i = 0; i < 6 && !(await p.locator('#s-film.dk-current').count()); i++) {
      await p.locator('#flow [data-dk=back]').tap().catch(() => {});
      await p.waitForTimeout(400);
    }
    await p.waitForFunction(() => /did not finish/.test((document.querySelector('#film-send .af-sendline') || {}).textContent || ''),
                            null, {timeout: 10000}).catch(() => {});
    const said = await p.locator('#film-send .af-sendline').textContent().catch(() => '');
    const have = await p.evaluate(up => fetch('/youtube/api/film/have?up=' + up).then(r => r.json()), first && first.up);
    puts.length = 0;
    const begun = p.waitForResponse(r => r.url().endsWith('/youtube/api/film/begin'), {timeout: 15000});
    await p.locator('#choose-film').waitFor({state: 'visible'});
    dev.queueFiles([path]);
    await p.locator('#choose-film').tap();
    const again = await (await begun).json();
    await p.locator('#film-send .af-sendline').getByText('is in').waitFor({timeout: 60000}).catch(() => {});
    const kept = await p.evaluate(async () => (await (await fetch('/__drafts/add%3Avideo')).json()).draft?.value?.data?.film);
    const whole = kept && kept.path ? (await Deno.stat(kept.path).catch(() => ({size: -1}))).size : -1;
    state = {said, have, again, puts: [...puts], kept, whole, size: wav.length};
    check('a film whose send was killed says so, and chosen again goes on from its last piece, whole',
          /did not finish/.test(said) && have.have === 4 << 20 && !have.done && again.up === first.up && again.have === 4 << 20 &&
          puts.length > 0 && puts[0] === 4 << 20 && !puts.includes(0) && whole === wav.length, state);
  } finally {
    p.off('request', onRequest);
    await p.unrouteAll({behavior: 'ignoreErrors'});
  }
}
async function otherPickers() {
  const files = await pickerFiles();
  await archivePicker('deck', files['deck.zip']);
  await archivePicker('book', files['linked-book.zip']);
  await p.locator('#flow [data-dk=next]').tap();
  await p.locator('#r-rec').waitFor({timeout: 90000});
  // The attachment page only reads its old upload receipt on entry. Deliver it after the picker returns.
  const receipt = await holdResponse('**/__drafts/addup%3Arecording', 'GET');
  try {
    await p.locator('#r-rec').tap();
    await receipt.ready;
    await dev.background();
    await dev.resume();
    dev.queueFiles([files['conte.wav']]);
    await p.locator('#choose').tap();
    await p.locator('#attach').waitFor();
    const response = p.waitForResponse(r => r.url().endsWith('/__drafts/addup%3Arecording'));
    receipt.release();
    await response;
    const verdict = await p.locator('#verdict').innerText();
    await p.locator('#attach').tap();
    await p.locator('#done').waitFor();
    const copy = await Deno.readFile(dev.tree + '/root/books/french/mini-fr/audio/conte.wav');
    const source = await Deno.readFile(files['conte.wav']);
    check('recording survives the older receipt and attaches the chosen audio', verdict.includes('Long enough') &&
          source.length === copy.length && source.every((b, i) => b === copy[i]), {verdict, bytes: copy.length});
  } finally {
    receipt.release();
    await p.unrouteAll({behavior: 'wait'});
  }
}
async function inbox() {
  const sample = await Deno.readFile(ROOT + '/tests/fixtures/later-exchange/sample.parseh-later.json');
  for (const [name, data] of [['first', sample], ['second', sample], ['bad', new TextEncoder().encode('{}')]]) {
    await Deno.writeFile(dev.inbox + '/' + name + '.parseh-later.json', data);
    await dev.open('/later/');
    const result = await dev.devicePost('/__later/inbox');
    const row = result.body.files.find(r => r.name === name + '.parseh-later.json');
    const ok = name === 'bad' ? row?.error === 'not a Review later file' :
               row?.source?.name === 'Example Reader' && row[name === 'first' ? 'added' : 'ignored'] === 5;
    check(name + ' share receipt after opening Review later', ok, result.body);
  }
}
async function news(kind, path, ago = 120) {
  // Seed a completion `ago` seconds old: 120 is long past the Activity's recent ends (lib/activity.py KEEP, 8 s);
  // 0 is a job ending while the page is open (finding 4.5's retained Books page: the pill's "Done" and the notice).
  // A retained page has heard the Activity list before it went to the background.
  const heard = p.waitForResponse(r => r.url().endsWith('/__activity') && r.ok(), {timeout: 15000});
  await dev.open(path);
  await heard;
  await p.waitForTimeout(1500);   // a job's end is kept in whole seconds: it ends after the page first heard the list
  if (kind === 'editor') {
    await p.locator('#src').fill('A draft I am still writing');
    await p.locator('#src').focus();
  }
  await dev.background();
  await dev.server.stop();
  const file = dev.tree + '/config/sync/jobs.json';
  await Deno.mkdir(dev.tree + '/config/sync', {recursive: true});
  const id = (ago ? 'e' : 'f').repeat(24), at = Math.floor(Date.now() / 1000) - ago;
  const link = '/m/settings/jobs/';
  const thing = 'Drawing for ' + kind;
  await Deno.writeTextFile(file, JSON.stringify({asked: {[id]: {id, kind: 'latex-draw', state: 'done',
    at, asked_at: at, taken_by_name: 'Desk', title: thing, meta: {thing, link}, news: true, drops: []}}, doing: {}}));
  await dev.server.start();
  let linkedAtAck = false;
  await p.route('**/__jobs/news/seen', async route => {
    linkedAtAck = await p.locator('.dk-notice a').evaluateAll((links, t) =>
      links.some(a => a.innerText.includes(t) && a.getClientRects().length), thing);
    await route.continue();
  });
  const ack = p.waitForResponse(r => r.url().endsWith('/__jobs/news/seen') && r.ok(),
                                {timeout: 5000}).then(() => true, () => false);
  if (kind === 'fresh') await dev.open(path);
  await p.evaluate(t => {
    window.ParsehApp = {...ParsehApp, notify: async () => ({shown: false})};
    // the Activity pill, watched: does it say this job's end, even for a moment?
    window.__pillSaid = false;
    setInterval(() => {
      const w = document.getElementById('parseh-activity');
      if (w && !w.hidden && w.getClientRects().length && w.innerText.includes(t)) window.__pillSaid = true;
    }, 100);
  }, thing);
  await dev.resume();
  await p.locator('.dk-notice').waitFor({timeout: 3000}).catch(() => {});
  const shown = await p.locator('.dk-notice').allInnerTexts();
  const href = await p.locator('.dk-notice a').evaluateAll(es => es.map(e => e.origin === location.origin && e.pathname + e.search + e.hash));
  await ack;
  await p.unroute('**/__jobs/news/seen');
  const unread = await p.evaluate(async () => (await (await fetch('/__jobs/news')).json()).news);
  await p.waitForTimeout(ago ? 2000 : 500);
  const pill = await p.evaluate(() => window.__pillSaid);
  const label = kind + (ago ? '' : ' (ending while open)');
  check(label + ' job result visible and linked before acknowledgment', shown.some(t => t.includes(thing)) &&
        href.includes(link) && linkedAtAck && !unread.length, {shown, href, linkedAtAck, unread});
  // The pill's "Done" is a moment's news for an end seen while the page is open (lib/activity.js, sayDone); the
  // notice is the result itself, the same on every page (docs/app-ui.md, "As built (a0.7.2)" item 5).
  if (kind !== 'editor') check(label + ': the Activity pill says the end only when it happened while the page was open',
                               pill === !ago, {pill, ago});
  if (kind === 'editor') {
    check('editor kept its draft, selection and focus', new URL(p.url()).pathname === path &&
          await p.locator('#src').evaluate(e => e.value === 'A draft I am still writing' && e === document.activeElement),
          await p.locator('#src').inputValue());
  }
}
async function limitedBuild() {
  // Simulate a development APK built without the two optional wheels. Use the real intake and reader.
  const limited = dev.run + '/limited-build';
  await Deno.mkdir(limited);
  await Deno.writeTextFile(limited + '/sitecustomize.py',
    "import sys\nsys.modules.update(pillow_heif=None, spacy_pkuseg=None)\n");
  dev.server.env.PYTHONPATH = limited + (dev.server.env.PYTHONPATH ? ':' + dev.server.env.PYTHONPATH : '');
  await dev.server.stop();
  await dev.server.start();
  await dev.open('/studio/doc/' + dev.seeded.docs[0].id + '/edit');
  const picture = dev.run + '/portrait.heic';
  await Deno.writeFile(picture, Uint8Array.from([0, 0, 0, 16, ...new TextEncoder().encode('ftypheic0000')]));
  dev.queueFiles([picture]);
  await p.locator('#ae-more').tap();
  await p.locator('#ae-m-add').tap();
  await p.locator('#ae-a-picture').tap();
  const refusal = p.getByText(/portrait.heic:/).first();
  await refusal.waitFor({state: 'visible'});
  const words = await refusal.innerText();
  check('HEIC refusal gives an action available on this device', /Save the picture as a JPEG/.test(words) &&
        !words.includes('Settings'), words);
  await dev.open('/books/chinese/mini-zh/reader/');
  await p.locator('#am-edit').tap();
  await p.locator('main .pass .w[data-c]:visible').first().tap();
  await p.locator('.dk-pencil:visible').tap();
  await p.locator('.ws-whynot:visible').tap();
  const why = await p.locator('.ws-why:visible').innerText();
  check('Chinese reader explains manual word division in this app', why.includes('Chinese') &&
        why.includes('by hand') && !why.includes('Settings'), why);
}
try {
  await picker();
  await killedUpload();
  await videoPickers();
  await killedFilm();
  await otherPickers();
  await inbox();
  await news('retained', '/m/books/');
  await news('retained', '/m/books/', 0);
  await news('fresh', '/m/books/');
  await news('editor', '/studio/doc/' + dev.seeded.docs[0].id + '/edit');
  await limitedBuild();
} finally {
  await dev.close();
  // the count, as the other suites say it (a0.7.5)
  console.log('app_android_findings: ' + results.filter(Boolean).length + ' passed, ' + results.filter(ok => !ok).length + ' failed');
}
if (results.some(ok => !ok)) Deno.exit(1);

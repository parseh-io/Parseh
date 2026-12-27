// SPDX-License-Identifier: GPL-3.0-or-later
// Browser test of Settings -> Backups (TO-DO §13.19), against Parseh's REAL handler, page and routes on a temporary
// tree (tests/backups_harness.py: every store of config/ and every shelf points at the tree, never the checkout's):
//   a) the hub has the door; the page says "never backed up" before anything is taken
//   b) Backup your settings and Backup everything download zips; the day becomes "today" on this page and on the
//      decks' and the studio's own pages (lib/backupday.js)
//   c) after a change, Load from backup of the settings: the plan says what differs and by which rule (a newer
//      reading place stays, a flag removed since stays removed), offers the prompt with no rule of its own, and
//      takes the backup's only where it is picked
//   d) a settings backup with one file damaged is refused in words, and nothing changes
//   e) a new computer (every shelf and store emptied): Load everything puts back the books, the videos, the studio,
//      the decks, the Anki card store, the clip tray and the settings -- a language of the person's with its file,
//      and a book's recording with its transcript and timings (TO-DO 6.16); every temporary file was staged in the
//      tree's own .tmp/ (lib/scratch.py) and none is left there
//   f) a damaged backup of everything is refused whole: nothing is written
//   g) a device let in sees the page and the days, a lock where loading is, and the server refuses it a load
//   h) 390 px wide: no sideways scroll
//   CHROME_BIN=... PARSEH_PYTHON=python3 deno run --allow-all tests/backups_door.mjs
import {chromium} from 'npm:playwright-core@1.52.0';
import { assert, eq, has, until, sleep, done, helper } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';

const root = await Deno.realPath(new URL('..', import.meta.url));
const python = Deno.env.get('PARSEH_PYTHON') || 'python3';


// tests/backups_harness.py through the one launcher: it binds its own port, says READY {json}, takes commands on stdin
const startHarness = args => startServer({harness: 'tests/backups_harness.py', args, ready: 'READY', ms: 90000});

const work = await Deno.makeTempDir({prefix: 'parseh-backups-door-'});
const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), args: ['--no-sandbox']});
let h = null, phone = null;
try {
  h = await startHarness([]);
  const base = `http://127.0.0.1:${h.info.port}`;
  const ctx = await browser.newContext({acceptDownloads: true, viewport: {width: 1280, height: 900}});
  const page = await ctx.newPage();
  // THE PAGE'S OWN WRITES, ENDED BEFORE THE TREE IS WIPED.  Every page sends this browser's settings that follow a
  // person to /__prefs 900 ms after it has read the server's (lib/prefs.js): sent after a wipe, they write
  // prefs.json into the "new computer" (part f's red, since the suite was written: a0.8.3 shows it the same with
  // the POST held).  So before a wipe the page sends what it holds at once, and the suite waits for every such write.
  let prefsWrites = 0;
  const isPrefsWrite = r => r.method() === 'POST' && new URL(r.url()).pathname === '/__prefs';
  page.on('request', r => { if (isPrefsWrite(r)) prefsWrites++; });
  // the server writes before it answers (serve.py /__prefs), and the page never reads the body: the answer's
  // arrival is the write's end
  page.on('response', r => { if (isPrefsWrite(r.request())) prefsWrites--; });
  page.on('requestfailed', r => { if (isPrefsWrite(r)) prefsWrites--; });
  const wipe = async () => {
    await page.evaluate(() => window.ParsehPrefs && window.ParsehPrefs.send());
    await until(() => prefsWrites === 0, "the page's own writes to /__prefs to end");
    await h.send({what: 'wipe'});
  };
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  await h.send({what: 'seed'});
  const before = await h.send({what: 'look'});
  assert(before.recording && before.narration.length === 2, 'the seeded book has a recording, a transcript and timings');

  console.log('a) the door, and no backup yet');
  await page.goto(base + '/settings/');
  assert(await page.locator('a.door[href="/settings/backups/"]').count() === 1, 'the Settings hub has a Backups door');
  await page.goto(base + '/settings/backups/');
  has(await page.locator('[data-backup-day="settings"]').first().textContent(), 'never backed up',
      'the settings were never backed up');

  console.log('b) the two backups download, and the day is said');
  async function download(selector, name) {
    const [d] = await Promise.all([page.waitForEvent('download'), page.click(selector)]);
    const path = `${work}/${name}`;
    await d.saveAs(path);
    return {path, suggested: d.suggestedFilename()};
  }
  const settingsZip = await download('a[data-get="settings"]', 'settings.zip');
  assert(/^parseh-settings-backup-\d{8}-\d{4}\.zip$/.test(settingsZip.suggested), 'the settings backup is named by its day');
  const everythingZip = await download('a[data-get="everything"]', 'everything.zip');
  assert(/^parseh-everything-\d{8}-\d{4}\.zip$/.test(everythingZip.suggested), 'the backup of everything is named by its day');
  // what is in it, read raw
  const names = new TextDecoder().decode(await new Deno.Command('unzip', {args: ['-Z1', everythingZip.path], stdout: 'piped'}).output().then(o => o.stdout));
  for (const n of ['parseh-everything.json', 'settings.zip', 'books.zip', 'videos.zip', 'studio.zip', 'decks.zip',
                   'cards/english/market/deck.json', 'cards/notetypes.json', 'clips/hello-abc123.png'])
    has(names, n, 'the backup of everything holds ' + n);
  assert(!names.includes('cards/build/'), "the card store's build/ is left out");
  // the books' part holds each book's `all of it` bundle, its recording inside (read raw, a zip in a zip)
  await helper('the books part taken out of the backup', 'unzip', ['-o', '-q', everythingZip.path, 'books.zip', '-d', work], {makes: `${work}/books.zip`});
  const shelfNames = new TextDecoder().decode(await new Deno.Command('unzip', {args: ['-Z1', `${work}/books.zip`], stdout: 'piped'}).output().then(o => o.stdout));
  has(shelfNames, 'mini-en-book-full.zip', 'the books part holds the book in its all-of-it shape');
  await helper("the book's bundle taken out of the books part", 'unzip', ['-o', '-q', `${work}/books.zip`, 'mini-en-book-full.zip', '-d', work], {makes: `${work}/mini-en-book-full.zip`});
  const bookNames = new TextDecoder().decode(await new Deno.Command('unzip', {args: ['-Z1', `${work}/mini-en-book-full.zip`], stdout: 'piped'}).output().then(o => o.stdout));
  for (const n of ['mini-en/audio/voice.mp3', 'mini-en/audio/voice.txt', 'mini-en/timings.json'])
    has(bookNames, n, "the book's bundle holds " + n);
  eq((await h.send({what: 'look'})).staged, [], "the backups were staged in the tree's .tmp/, and nothing is left there");
  const inner = new TextDecoder().decode(await new Deno.Command('unzip', {args: ['-Z1', settingsZip.path], stdout: 'piped'}).output().then(o => o.stdout));
  for (const n of ['config/prefs.json', 'config/prompts.json', 'config/languages.json', 'lang/eu.tex', 'docs/eu.md'])
    has(inner, n, 'the settings backup holds ' + n);
  assert(!inner.includes('network.json'), 'the settings backup leaves out network.json');
  const dayOf = async (k, want) => until(async () => {
    await page.evaluate(() => window.ParsehBackupDay && window.ParsehBackupDay.fill());
    await sleep(250);
    return (await page.locator(`[data-backup-day="${k}"]`).first().textContent()).includes(want);
  }, 'the day of ' + k + ' says ' + want);
  await page.reload();
  let today = true;
  for (const k of ['settings', 'everything', 'book', 'video', 'studio', 'decks']) today = (await dayOf(k, 'today')) && today;
  assert(today, 'every shelf says its last backup was today (the backup of everything holds them all)');
  await page.goto(base + '/exercises/');
  assert(await dayOf('decks', 'last backup: today'), "the decks' own page says the day of the last backup");
  await page.goto(base + '/studio/');
  assert(await dayOf('studio', 'last backup: today'), "the studio's Backup menu says the day of the last backup");

  console.log('c) loading the settings merges them');
  await h.send({what: 'change'});
  await page.goto(base + '/settings/backups/');
  const [chooser] = await Promise.all([page.waitForEvent('filechooser'), page.click('button[data-load="settings"]')]);
  await chooser.setFiles(settingsZip.path);
  await until(() => page.locator('[data-plan] tr[data-row]').count(), 'the plan is shown');
  const plan = await page.locator('[data-plan]').innerText();
  has(plan, 'the later change wins', 'the reading place is decided by the later change');
  has(plan, 'stays removed', 'a flag removed after the backup stays removed');
  assert(await page.locator('[data-plan] tr[data-row^="prompts.json:"] input[value="backup"]').count() === 1,
         'the prompt that differs is offered, with no rule of its own');
  assert(await page.locator('[data-plan] tr[data-row^="prompts.json:"] input[value="mine"]').isChecked(),
         'yours is kept unless the backup’s is picked');
  has(await page.locator('[data-said="settings"]').textContent(), 'Nothing is loaded until', 'nothing is loaded yet');
  eq((await h.send({what: 'look'})).prompts.brief, 'Answer at length.', 'reading the backup wrote nothing');
  await page.check('[data-plan] tr[data-row^="prompts.json:"] input[value="backup"]');
  await page.click('[data-plan] button[data-apply]');
  await until(async () => (await page.locator('[data-said="settings"]').textContent()).startsWith('Loaded'), 'loaded');
  const after = await h.send({what: 'look'});
  eq(after.prompts.brief, 'Answer in one line.', 'the prompt picked is the backup’s');
  eq(after.places['/books/english/mini-en/reader/'].i, 9, 'the newer reading place stays');
  eq(after.flags.length, 1, 'the flag removed since stays removed, the other is there');
  eq(after.analysis.lookup, 'assist', 'a choice not picked stays yours');

  console.log('d) a damaged settings backup is refused');
  await h.send({what: 'damage', from: settingsZip.path, to: `${work}/settings-bad.zip`, member: 'config/prompts.json'});
  const [c2] = await Promise.all([page.waitForEvent('filechooser'), page.click('button[data-load="settings"]')]);
  await c2.setFiles(`${work}/settings-bad.zip`);
  await until(async () => (await page.locator('[data-said="settings"]').textContent()).includes('damaged'), 'the damaged backup is refused');
  has(await page.locator('[data-said="settings"]').textContent(), 'config/prompts.json', 'the refusal names the file');
  eq(await h.send({what: 'look'}), after, 'nothing changed');

  console.log('e) a new computer: load everything');
  await wipe();
  const bare = await h.send({what: 'look'});
  eq([bare.books, bare.videos, bare.docs, bare.decks, bare.anki, bare.clips, bare.languages],
     [[], [], [], [], [], [], []], 'the new computer is empty');
  await page.goto(base + '/settings/backups/');
  const [c3] = await Promise.all([page.waitForEvent('filechooser'), page.click('button[data-load="everything"]')]);
  await c3.setFiles(everythingZip.path);
  await until(async () => (await page.locator('[data-said="everything"]').textContent()).includes('Loaded from a backup'), 'everything is loaded', {ms: 90000});
  const said = await page.locator('[data-said="everything"]').innerText();
  for (const part of ['settings', 'books', 'videos', 'studio', 'decks', 'cards', 'clips'])
    has(said, part + ':', 'the answer says what became of ' + part);
  assert(!said.includes('not loaded'), 'no part was refused (' + said.replace(/\n/g, ' | ') + ')');
  const moved = await h.send({what: 'look'});
  eq(moved.books, before.books, 'the books came back');
  eq(moved.recording, before.recording, "the book's recording came back, byte for byte");
  eq(moved.narration, before.narration, "its transcript and its timings came back with it");
  eq(moved.staged, [], "loading staged in the tree's .tmp/, and left nothing there");
  eq(moved.videos, before.videos, 'the videos came back');
  eq(moved.docs, before.docs, 'the studio documents came back');
  eq(moved.decks, before.decks, 'the exercise decks came back');
  eq(moved.anki, before.anki.filter(n => !n.startsWith('build/')), 'the Anki card store came back, without its build/');
  eq(moved.clips, before.clips, 'the clip tray came back');
  eq(moved.prompts, {brief: 'Answer in one line.'}, 'the prompts came back');
  eq(moved.places, before.places, 'the reading places came back');
  eq(moved.flags, before.flags, 'the flags to review later came back');
  eq(moved.settings, before.settings, 'the settings that follow you and the names of the levels came back');
  eq([moved.languages, moved.eu_tex, moved.eu_known], [['eu'], true, true],
     'the language of the person’s came back with its LaTeX file, and is known at once');
  assert(!moved.config.includes('network.json'), 'no network.json came with it');

  console.log('f) a damaged backup of everything is refused whole');
  await wipe();
  await h.send({what: 'damage', from: everythingZip.path, to: `${work}/everything-bad.zip`, member: 'clips/hello-abc123.png'});
  const [c4] = await Promise.all([page.waitForEvent('filechooser'), page.click('button[data-load="everything"]')]);
  await c4.setFiles(`${work}/everything-bad.zip`);
  await until(async () => (await page.locator('[data-said="everything"]').textContent()).includes('damaged'), 'the damaged backup is refused', {ms: 60000});
  has(await page.locator('[data-said="everything"]').textContent(), 'nothing was loaded', 'it says nothing was loaded');
  const still = await h.send({what: 'look'});
  eq([still.books, still.docs, still.languages, still.config.filter(n => n !== 'backups.json')], [[], [], [], []],
     'nothing at all was written');

  console.log('h) 390 px: no sideways scroll');
  for (const scheme of ['light', 'dark']) {
    const m = await browser.newContext({viewport: {width: 390, height: 800}, colorScheme: scheme});
    const mp = await m.newPage();
    await mp.goto(base + '/settings/backups/');
    eq(await mp.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, 'no sideways scroll, ' + scheme);
    await m.close();
  }
  eq(errors, [], 'no script error on the pages');

  console.log('g) a device let in');
  phone = await startHarness(['--as-phone']);
  const pbase = `http://127.0.0.1:${phone.info.port}`;
  const pp = await ctx.newPage();
  await pp.goto(pbase + '/settings/backups/');
  assert(await pp.locator('button[data-load="settings"]').isDisabled(), 'the settings load button is shut');
  assert(await pp.locator('button[data-load="everything"]').isDisabled(), 'the everything load button is shut');
  has(await pp.locator('.lockline').first().textContent(), 'computer only', 'a lock says why');
  assert(await pp.locator('a[data-get="settings"]').count() === 1, 'taking a backup is still offered');
  const refused = await pp.evaluate(async () => {
    const r = await fetch('/settings/api/backups/settings/read', {method: 'POST', body: 'x'});
    return [r.status, (await r.json()).error];
  });
  eq(refused[0], 403, 'the server refuses a load from a device let in');
  has(refused[1], 'computer', 'in the setting’s own words');
} finally {
  await browser.close();
  if (h) await h.stop();
  if (phone) await phone.stop();
  await Deno.remove(work, {recursive: true}).catch(() => {});
}
done();

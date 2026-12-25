// SPDX-License-Identifier: GPL-3.0-or-later
import { check as assert, check, done, failed } from './lib/check.mjs';   // soft: every boot is checked, whatever the one before came to
import { startServer } from './lib/server.mjs';
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/hub_inbox.mjs
//
// THE TESTS' HUBS KEEP THE ANKI SYNC INBOX IN THEIR TEMPORARY TREE.  Four
// tests boot the real hub (serve.main) over a temporary toolbox and point
// every store it writes into it: tests/cardkit_harness.py's `serve`, and the
// boot code inside tests/player_cards.mjs, tests/youtube_capture.mjs and
// tests/book_cards.mjs -- read out of those files here, so it is their own
// code that runs.  The Anki store is pointed there by ytpages.ANKI; the sync
// wizard's inbox is ytpages.INBOX, worked out once from the real anki/ when
// ytpages is imported, and has to be pointed there as well.  For each boot,
// an .apkg is dropped on /anki/sync/ the way a person does it (step 1's
// "I have the file →", then the drop zone's file picker), and the file is
// looked for on the disk: in <tmp>/anki/inbox/, and NOT in the repository's
// youtube/anki/inbox/.  Anything the drop put in the repository is taken out
// again, pass or fail.
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const td = new TextDecoder();
// every boot is checked, whatever the one before it came to
async function listing(dir) {
  const out = [];
  try { for await (const e of Deno.readDir(dir)) out.push(e.name); } catch (_) { return null; }
  return out.sort();
}

// the boot code of each test, as that test runs it
async function between(file, re) {
  const m = (await Deno.readTextFile(file)).match(re);
  if (!m) throw Error('FAIL: no boot code found in ' + file);
  return m[1];
}
const BOOTS = [
  {name: 'tests/cardkit_harness.py serve', harness: 'tests/cardkit_harness.py', args: tmp => ['serve', tmp, '{port}']},
  {name: 'tests/player_cards.mjs BOOT', code: await between('tests/player_cards.mjs', /const BOOT = `([\s\S]*?)`;\n/),
   args: tmp => [root, tmp, '{port}']},
  {name: 'tests/youtube_capture.mjs BOOT', code: await between('tests/youtube_capture.mjs', /const BOOT = `([\s\S]*?)`;\n/),
   args: tmp => [root, tmp, '{port}']},
  {name: 'tests/book_cards.mjs SERVE', code: await between('tests/book_cards.mjs', /const SERVE = String\.raw`([\s\S]*?)`;\n/),
   args: tmp => [tmp, '{port}']},
];

const REPO_INBOX = root + '/youtube/anki/inbox';
const repoBefore = await listing(REPO_INBOX);
const WORK = await Deno.makeTempDir({prefix: 'parseh-hub-inbox-'});
// an .apkg is a zip: this one holds a single small file, which is all the
// upload looks at (it must start as a zip does)
const APKG = WORK + '/inbox-check.apkg';
{
  const o = await new Deno.Command(PY, {args: ['-c',
    'import sys, zipfile\nwith zipfile.ZipFile(sys.argv[1], "w") as z:\n    z.writestr("media", "{}")', APKG]}).output();
  if (o.code) throw Error(td.decode(o.stderr));
}
const apkgBytes = await Deno.readFile(APKG);

// whatever a drop put in the repository goes again
async function tidyRepo() {
  const now = await listing(REPO_INBOX);
  if (!now) return;
  for (const n of now) if (!(repoBefore || []).includes(n)) await Deno.remove(`${REPO_INBOX}/${n}`).catch(() => {});
  if (repoBefore === null) await Deno.remove(REPO_INBOX).catch(() => {});
}

const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
let hub = null;
try {
  for (const boot of BOOTS) {
    console.log(boot.name);
    const tmp = await Deno.makeTempDir({dir: WORK, prefix: 'tree-'});
    await Deno.mkdir(tmp + '/root/youtube/videos', {recursive: true});
    await Deno.symlink(root + '/lib', tmp + '/root/lib');
    await Deno.symlink(root + '/youtube/lib', tmp + '/root/youtube/lib');
    for (const d of ['library', 'exercises', 'anki', 'tray']) await Deno.mkdir(`${tmp}/${d}`);
    // a boot code another suite runs as `python -c` is run here from a file of it, with the same arguments after it
    let harness = boot.harness;
    if (boot.code) { harness = `${tmp}/boot.py`; await Deno.writeTextFile(harness, boot.code); }
    hub = await startServer({harness, args: boot.args(tmp), ready: '/clips/api/status'});
    const B = hub.base;
    const page = await browser.newPage({viewport: {width: 1280, height: 900}});
    await page.goto(B + '/anki/sync/');
    await page.click('[data-done="1"]');
    await page.waitForSelector('#drop');
    const chooser = page.waitForEvent('filechooser');
    await page.click('#drop');
    await (await chooser).setFiles(APKG);
    await page.waitForFunction(() => { const i = document.getElementById('upinfo');
      return !i.hidden && /good|bad/.test(i.className); }, null, {timeout: 15000});
    const said = await page.evaluate(() => [document.getElementById('upinfo').className, document.getElementById('upinfo').textContent]);
    assert(said[0].includes('good') && /^Saved as /.test(said[1]), 'the page takes the drop: ' + said[1]);
    const inTree = (await listing(tmp + '/anki/inbox')) || [];
    const saved = inTree.filter(n => n.endsWith('-inbox-check.apkg'));
    const bytes = saved.length === 1 ? await Deno.readFile(`${tmp}/anki/inbox/${saved[0]}`) : new Uint8Array();
    assert(saved.length === 1 && bytes.length === apkgBytes.length && bytes.every((b, i) => b === apkgBytes[i]),
           'the file is in the temporary tree\'s anki/inbox/, byte for byte: ' + JSON.stringify(inTree));
    const repoNow = await listing(REPO_INBOX);
    assert(JSON.stringify(repoNow) === JSON.stringify(repoBefore),
           'and the repository\'s youtube/anki/inbox/ is as it was: ' + JSON.stringify(repoBefore) + ' -> ' + JSON.stringify(repoNow));
    check(!/Traceback/.test(hub.log()), 'no traceback in the hub\'s log');
    await page.close();
    await hub.stop(); hub = null;
    await tidyRepo();
  }
} catch (e) {
  failed(String(e.stack || e));
  if (hub) console.log('hub log tail:\n' + hub.log().slice(-2000));
} finally {
  await browser.close();
  if (hub) await hub.stop().catch(e => failed(String(e)));
  await tidyRepo();
  await Deno.remove(WORK, {recursive: true}).catch(() => {});
}
done();

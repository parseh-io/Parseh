// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { assert, eq, until, failed, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_solo.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// SENTENCES WITH NO TRANSLATION (the a0.8.0 improvements' workstream 5, lane D), driven on the real hub
// (tests/words_harness.py's tree, with two changes made here: the Italian pack gains `forno`, one meaning, whose
// only sentences have no translation, and `riva`, two meanings, likewise -- tests/words_fixture.py solo_words();
// and the pair's corpus is made one of the older format, format 2), with a mouse at 1280x800 and a finger at
// 390x844 in the app mode:
//
//  a) THE PAIR'S PAGE names the source and how many words it helps; "The sentences the door may use" lists five (a0.8.5: 3, your own chunks, allows what 2 allows)
//  b) A WORD THAT HAD NO SENTENCE gets a bank cloze from a sentence with no translation, cued by its meaning;
//     every other word of the sentence answers a tap with its meaning; the ⓘ sheet says the meaning is the
//     dictionary's, with Tatoeba's number, author and licence; Bad sentence takes it away and the next one is
//     the word's other sentence
//  c) and a meaning choice, from the word to its meaning, on the computer and in the app at a phone's width
//  d) WITH "LOWEST SOURCE" AT 4 none is drawn: the words only such sentences teach are not studied at all
//  e) SENTENCES OF THE OLDER FORMAT still open; their pair's page says so and offers to get them again, the size
//     said first (and the part of it that is sentences with no translation), and after, the offer is gone
//  h) AND IT IS GONE WHATEVER HAPPENED TO THE PAGE MEANWHILE (a0.8.8), each forced: one of the page's questions how
//     far the job is got no answer; the page was drawn again while the sheet was open; the job, asked for from
//     another page, ended between the state this page was drawn from and its first look at the jobs
//  i) the same for the page's other downloads: a dictionary, a frequency list, a list of sounds, a translation model
//  g) A PACK THE REAL BUILDER MADE (lib/wordpack.py, not a fixture row): Spanish glossed in English, from a
//     corpus of format 3 and a dictionary made here, where horno's one translated sentence is too short to use;
//     the builder reads the sentences nobody translated for it, and horno is studied from them -- a bank cloze
//     cued by its meaning and a meaning choice, its one harder word at most tapped (a0.8.3), on the computer and in the app at 390px
//  f) nothing went wrong: no page error, no traceback, the checkout's config/ as it was
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-words-solo-'});
const td = new TextDecoder();
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function run(cmd, args) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';
const ANDROID = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Mobile Safari/537.36';
const SHAPE = `
import sys, sqlite3, os, time
from pathlib import Path
tmp = Path(sys.argv[2])
sys.path.insert(0, "tests")
import words_harness
words_harness.point(tmp)
import wordpack, corpus, words_fixture as F
it = F.italian(wordpack.path_for("it", "en"), extra=F.solo_words())
# built from the harness's Italian dictionary (tests/words_harness.py), as a real build would say
it.execute("INSERT OR REPLACE INTO meta VALUES ('dict_built', '2026-11-20')")
it.commit(); it.close()
# the pair's sentences, as a Parseh before a0.8.0's improvements fetched them: no sentences with no translation
# (the file older than the pack, as it was when the pack was built)
path = corpus.path_for("it", "en")
c = sqlite3.connect(path)
c.executescript("DROP TABLE solo; DROP TABLE stok; DROP TABLE coll;")
c.commit(); c.close()
t = time.time() - 60
os.utime(path, (t, t))

# SPANISH, BUILT FOR REAL: a corpus of format 3 (corpus.create's) with three sentences nobody translated, and a
# dictionary; horno's one translated sentence is two words long, too short for any exercise
import lookup
D = [(1, "el", "article", "the", ["la", "los", "las"]), (2, "ser", "verb", "to be", ["es", "son"]),
     (3, "horno", "noun", "oven", []), (4, "abuela", "noun", "grandmother", []),
     (5, "viejo", "adj", "old", ["vieja"]), (6, "muy", "adv", "very", []), (7, "caliente", "adj", "hot", []),
     (8, "ahora", "adv", "now", []), (9, "poner", "verb", "to put", ["pongo"]), (10, "pastel", "noun", "cake", []),
     (11, "en", "prep", "in", []), (12, "de", "prep", "of", ["del"]), (13, "y", "conj", "and", []),
     (14, "listo", "adj", "ready", ["lista"]), (15, "este", "pron", "this", ["esta"]),
     (16, "perro", "noun", "dog", []), (17, "grande", "adj", "big", []), (18, "gato", "noun", "cat", []),
     (19, "jardín", "noun", "garden", []), (20, "casa", "noun", "house", []), (21, "estar", "verb", "to be", ["está"])]
d = lookup.create(lookup.path_for("es"))
for eid, head, pos, sense, forms in D:
    d.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (eid, head, pos, sense))
    for f in [head] + forms:
        d.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (f, eid))
d.execute("INSERT INTO topic VALUES (3, 0, 'cooking')")
d.executemany("INSERT INTO meta VALUES (?,?)", [("licence", "CC BY-SA 4.0"), ("built", "2026-12-01")])
d.commit(); d.close()
PAIRS = [("¡El horno!", "The oven!"),
         ("El perro es muy viejo.", "The dog is very old."), ("La abuela es muy vieja ahora.", "Grandmother is very old now."),
         ("El pastel está listo ahora.", "The cake is ready now."), ("Este pastel es muy grande.", "This cake is very big."),
         ("El gato está en el jardín.", "The cat is in the garden."), ("La casa de la abuela es grande.", "Grandmother's house is big."),
         ("El perro de la abuela está en la casa.", "Grandmother's dog is in the house."),
         ("El gato es muy grande y viejo.", "The cat is very big and old."), ("La casa está caliente ahora.", "The house is hot now."),
         ("Pongo el pastel en la casa.", "I put the cake in the house."), ("Este jardín es muy grande.", "This garden is very big.")]
SOLOS = [("El horno de la abuela es viejo.", 8001, "lucia", 5), ("Pongo el pastel en el horno ahora.", 8002, "marco", 3),
         ("El horno está caliente y el pastel está listo.", 8003, "", None)]
c = corpus.create(corpus.path_for("es", "en"))
df = {}
for i, (src, dst) in enumerate(PAIRS):
    pid = c.execute("INSERT INTO pair (src, dst, src_no, dst_no, src_by, dst_by) VALUES (?,?,?,?,?,?)",
                    (src, dst, 9000 + i, 9500 + i, "ann", "bob")).lastrowid
    ws = corpus.words_of("es", src)
    c.executemany("INSERT INTO tok (word, pair_id) VALUES (?,?)", [(w, pid) for w in ws])
    for w in ws:
        df[w] = df.get(w, 0) + 1
c.executemany("INSERT INTO df (word, n) VALUES (?,?)", sorted(df.items()))
for src, no, by, skill in SOLOS:
    sid = c.execute("INSERT INTO solo (src, ref, src_no, src_by, skill, licence) VALUES (?,?,?,?,?,?)",
                    (src, "solo:%d" % no, no, by, skill, "CC BY 2.0 FR")).lastrowid
    c.executemany("INSERT INTO stok VALUES (?,?)", [(w, sid) for w in dict.fromkeys(corpus.words_of("es", src))])
c.executemany("INSERT INTO meta (key, value) VALUES (?,?)", [("pairs", str(len(PAIRS))), ("built", "2026-12-01"),
                                                            ("solo", str(len(SOLOS)))])
c.commit(); c.close()
os.utime(corpus.path_for("es", "en"), (t, t))
wordpack.build("es", "en", say=lambda *a: None)
p = sqlite3.connect(wordpack.path_for("es", "en"))
got = p.execute("SELECT source, ref FROM sent WHERE key = 'horno' ORDER BY id").fetchall()
assert got and all(s == 5 for s, _r in got), got
print("horno", got)
`;

// the pair's sentences made one of the older format again, beside the file and moved over it, as a real one comes
const OLDER = `
import sys, sqlite3, os, shutil
from pathlib import Path
sys.path.insert(0, "tests")
import words_harness
words_harness.point(Path(sys.argv[2]))
import corpus
path = corpus.path_for("it", "en")
shutil.copy2(path, path + ".older")
c = sqlite3.connect(path + ".older")
c.executescript("DROP TABLE IF EXISTS solo; DROP TABLE IF EXISTS stok; DROP TABLE IF EXISTS coll;")
c.commit(); c.close()
os.replace(path + ".older", path)
`;

const configBefore = (await run(PY, ['-c', OWN])).out;
const built = await run(PY, ['tests/words_harness.py', 'build', TMP]);
if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
const shaped = await run(PY, ['-c', SHAPE, 'x', TMP]);
if (shaped.code) throw Error('the tree could not be shaped:\n' + shaped.err + shaped.out);
// the hub over the tree this suite built (TMP): the launcher binds its port and keeps its log
const srv = await startServer({harness: 'tests/words_harness.py', args: ['serve', TMP, '{port}'], ready: '/__activity', ms: 90000});
const B = srv.base;
const KNOWN = [/\/mt\/(en-en|engine)\/meta\.json/, /Failed to load resource: the server responded with a status of 404/];
const errors = [];
function watch(page, label) {
  page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
  page.on('console', m => { if (m.type() === 'error' && !KNOWN.some(k => k.test(m.text()))) errors.push(`${label}: console: ${m.text()}`); });
  page.on('response', r => { if (r.status() >= 400 && r.status() !== 404) errors.push(`${label}: ${r.status()} ${r.request().method()} ${r.url()}`); });
}
// the answers a part lost on purpose: the browser says each in its console, this many times on this page and no more
function lostOnPurpose(label, n) {
  const said = `${label}: console: Failed to load resource: net::ERR_CONNECTION_RESET`;
  eq(errors.filter(e => e === said).length, n, label + ': the browser names what was lost on purpose, and only that');
  for (let i = errors.length - 1; i >= 0; i--) if (errors[i] === said) errors.splice(i, 1);
}
async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: true});
}
let browser, failure;
async function ctxOf(phone) {
  const opts = phone ? {viewport: {width: 390, height: 844}, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: ANDROID}
    : {viewport: {width: 1280, height: 800}};
  const ctx = await browser.newContext(opts);
  const mode = phone ? 'mobile' : 'browser';
  await ctx.addCookies([{name: 'parseh_mode', value: mode, url: B}]);
  await ctx.addInitScript(m => { try { localStorage.setItem('parseh_mode', m); } catch (e) {} }, mode);
  if (phone) {
    // the app mode, as words_door.mjs shows it to the pages: the cookie `parseh_app` its server sets
    await ctx.addInitScript(() => {
      const d = Object.getOwnPropertyDescriptor(Document.prototype, 'cookie');
      Object.defineProperty(document, 'cookie', {configurable: true, set(v) { d.set.call(document, v); },
        get() { const c = d.get.call(document); return c + (c ? '; ' : '') + 'parseh_app=android'; }});
    });
  }
  return ctx;
}
/* EVERY TOPIC, CHOSEN (a0.8.5, dcafad7f): a study address that names a topic is saved as the pair's lasting choice
   (lib/words.js arrive(); docs/words.md, "What to study"), so a plain /study after one studies that topic still.
   What a person does to study everything again: "Every topic" in the What to study sheet, which saves this
   (lib/words.js saveChoice), asked from the pair's own page so that it goes with the page's cookies. */
async function everyTopic(ctx) {
  const page = await ctx.newPage();
  await page.goto(B + '/words/it-en/');
  const r = await page.evaluate(() => fetch('/words/api/settings', {method: 'POST', credentials: 'same-origin',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({code: 'it', gloss: 'en', changes: {study_choice: {topic: '', levels: [], only: false}}})})
    .then(r => r.status));
  await page.close();
  return r;
}
async function open(ctx, path, label) {
  const page = await ctx.newPage();
  watch(page, label || path);
  await page.goto(B + path);
  return page;
}
const sideways = page => page.evaluate(() => document.scrollingElement.scrollWidth - innerWidth);
const cur = page => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current());
async function setting(page, key, value) {
  const row = page.locator(`.wd-settings [data-setting="${key}"]`);
  const box = row.locator('input[type="checkbox"]');
  const resp = page.waitForResponse(r => r.url().endsWith('/words/api/settings') && r.request().method() === 'POST');
  if (await box.count()) await box.setChecked(!!value);
  else await row.locator('select').selectOption(String(value));
  eq((await resp).status(), 200, `setting ${key} = ${value} saved`);
}
const studied = async page => {
  await until(async () => (await cur(page)) || await page.locator('#study-done').isVisible(), 'an exercise or the end', {ms: 10000});
  return await cur(page);
};
// Get, in the sheet: pressed, and the server's answer that the job is started (a press that started nothing is said so)
async function getGo(page) {
  const said = page.waitForResponse(r => r.url().endsWith('/lookup/api/getcorpus'));
  await page.locator('.wd-sheet [data-get-go]').click();
  const j = await (await said).json();
  assert(j.ok === true, 'Get pressed: the sentences are being got' + (j.ok ? '' : ': ' + JSON.stringify(j)));
}
// the offer to get the sentences again, gone; where it stays, what its line says is in the red
async function offerGone(page, what) {
  let line = '';
  try {
    await until(async () => {
      line = await page.locator('[data-corpus-old] [data-get-line]').textContent({timeout: 1000}).catch(() => '');
      return !(await page.locator('[data-corpus-old]').count());
    }, what, {ms: 20000});
  } catch (e) { e.message += '; the offer\'s line says: "' + line + '"'; throw e; }
}
async function pairPage(ctx) {
  const pair = await open(ctx, '/words/it-en/', 'pair it-en');
  await pair.waitForSelector('.wd-settings');
  await pair.locator('.wd-settings summary').click();
  return pair;
}
// the sentence's other words, each a button that shows its meaning on a tap
// built=true: a pack the real builder made, where a sentence nobody translated is helped as a translated one is,
// by at most its one harder word, never a closed-class word (fixes.md 17, RULE_SOLO_ONE_HELP, a0.8.3)
async function tapsAll(st, where, built = false) {
  const r = await cur(st);
  const helps = st.locator('#study-stage .wd-help');
  eq(await helps.count(), r.help.length, where + ': every word the pack can gloss is a button (' + r.help.length + ')');
  if (built) assert(r.help.length <= 1, where + ': at most the one harder word (' + r.help.map(h => h.word) + ')');
  else assert(r.help.length >= 2, where + ': and there are several of them, not the one harder word');
  for (let i = 0; i < r.help.length; i++) {
    const b = helps.nth(i);
    await b.click();
    const word = await b.innerText();
    const h = r.help.find(x => x.word === word);
    eq(await st.locator('.wd-help-says').innerText(), word + ' — ' + h.gloss, where + `: “${word}” tapped shows its meaning`);
  }
}

try {
browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const desk = await ctxOf(false);

console.log('a) the pair\'s page names the source; the setting lists five (a0.8.5: 3 allows what 2 allows)');
{
  const pair = await pairPage(desk);
  const said = await pair.locator('[data-pack-state="current"]').innerText();
  assert(/sentences with no translation, shown with the dictionary’s meaning \(2 words had too few translated ones\)|sentences with no translation, shown with the dictionary's meaning \(2 words had too few translated ones\)/.test(said),
         'the pack names the sentences with no translation and the words they help: ' + said);
  const opts = await pair.locator('.wd-settings [data-setting="lowest_source"] option').evaluateAll(os => os.map(o => [o.value, o.textContent]));
  // (a0.8.5, the books-first brief B6: your own books are used at every setting, so 3 is no longer offered)
  eq(opts.map(o => o[0]), ['1', '2', '4', '5', '6'], 'five choices: 3 allows what 2 allows');
  assert(/no translation/.test(opts[3][1]) && /everything/i.test(opts[4][1]), 'five is the sentences with no translation, six everything');
  eq(await pair.locator('.wd-settings [data-setting="lowest_source"] select').inputValue(), '6', 'everything by default');
  await setting(pair, 'direction', 'production');
  await shot(pair, 'a-pair-page');
  await pair.close();
}

console.log('b) a word that had no sentence: a bank cloze cued by its meaning');
{
  // THE NEXT NEW WORD IS DRAWN (a0.8.5, own books first C): forno, new, is reached by moving the pair's seed --
  // "cane" written as a review due far ahead, more answers behind it each try -- as tests/words_sentence.mjs does
  await Deno.mkdir(`${TMP}/words/it-en/schedule`, {recursive: true});
  const at = '2026-01-10T09:00:00+00:00';
  for (let k = 1, ok = false; !ok; k++) {
    if (k > 60) throw Error('FAIL: it-en: no seed drew forno as a bank cloze');
    await Deno.writeTextFile(`${TMP}/words/it-en/schedule/cane.json`, JSON.stringify({head: 'cane', trans: '', level: 1,
      rank: 40, introduced: at, state: {state: 'review', due: '2099-01-01T09:00:00+00:00', step: 0, interval: 40, ease: 2.5,
      reps: 6, lapses: 0, last_review: at}, history: Array.from({length: k}, () => ({at, rating: 'good', result: 'right',
      before: 'review', form: 2, ref: '', trans: ''}))}));
    const x = await (await fetch(B + '/words/api/next', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({code: 'it', gloss: 'en', filter: {topic: 'noun.artifact'}})})).json();
    ok = !!(x && x.unit === 'forno' && x.form === 1);
  }
  const st = await open(desk, '/words/it-en/study?topic=noun.artifact', 'study forno');
  const r = await studied(st);
  eq([r && r.unit, r && r.form], ['forno', 1], 'forno, new, as a bank cloze');
  assert(/^solo:700[12]$/.test(r.sentence), 'from a sentence with no translation: ' + r.sentence);
  eq(r.cue, ['oven'], 'the cue is the meaning');
  // (a0.8.1, workstream 4: the cue a block of its own under the question, in the gloss language)
  assert(/The word means:(?![^]*oven)/.test(await st.locator('#study-stage .ex-prompt').innerText()) &&
         (await st.locator('#study-stage [data-wd-cue]').innerText()).trim() === 'oven', 'written where a translation would be');
  await tapsAll(st, 'on the computer');
  await shot(st, 'b-bank-cloze');
  await st.locator('#btn-origin').click();
  const sheetText = await st.locator('.wd-sheet, [role="dialog"]').last().innerText();
  assert(/with no translation: the meaning shown is the dictionary’s|with no translation: the meaning shown is the dictionary's/.test(sheetText), 'the ⓘ sheet says the meaning is the dictionary\'s');
  const no = r.sentence.split(':')[1];
  assert(await st.locator(`a[href="https://tatoeba.org/sentences/show/${no}"]`).count() === 1, 'with Tatoeba\'s number, linked');
  assert(/by (lucia|marco)/.test(sheetText) && /CC BY 2\.0 FR/.test(sheetText), 'its author and its licence');
  await shot(st, 'b-origin');
  const blocked = page => page.waitForResponse(x => x.url().endsWith('/words/api/block'));
  const resp = blocked(st);
  await st.locator('[data-bad]').click();
  eq((await resp).status(), 200, 'Bad sentence: blocked');
  const first = r.sentence;
  const again = await until(async () => { const x = await cur(st); return x && x.sentence !== first ? x : null; }, 'the next exercise', {ms: 10000});
  eq(again.unit, 'forno', 'the word again');
  assert(/^solo:700[12]$/.test(again.sentence) && again.sentence !== first, 'from its other sentence: ' + again.sentence);
  await st.close();
}

console.log('c) a meaning choice, on the computer and in the app at 390px');
{
  const pair = await pairPage(desk);
  await setting(pair, 'direction', 'comprehension');
  await pair.close();
  for (const phone of [false, true]) {
    const ctx = phone ? await ctxOf(true) : desk;
    const where = phone ? 'in the app at 390px' : 'on the computer';
    const st = await open(ctx, '/words/it-en/study?topic=noun.artifact', 'meaning choice ' + where);
    const r = await studied(st);
    eq([r && r.unit, r && r.form, r && r.answer], ['forno', 5, 'oven'], where + ': forno, a meaning choice, its meaning the dictionary\'s');
    assert(/^solo:/.test(r.sentence), where + ': from a sentence with no translation');
    eq(await st.locator('#study-stage .seg-colour').allTextContents(), ['forno'], where + ': the word in colour in the sentence');
    await tapsAll(st, where);
    if (phone) eq(await sideways(st), 0, where + ': nothing sideways');
    await shot(st, phone ? 'c-meaning-choice-phone' : 'c-meaning-choice-desk');
    await st.close();
    if (phone) await ctx.close();
  }
}

console.log('d) "lowest source" at 4: none is drawn');
{
  const pair = await pairPage(desk);
  await setting(pair, 'lowest_source', '4');
  await pair.close();
  const st = await open(desk, '/words/it-en/study?topic=noun.artifact', 'lowest 4');
  eq(await studied(st), null, 'forno and riva have no sentence of the four sources: nothing to study');
  assert(await st.locator('#study-done').isVisible(), 'the study page says there is nothing to study');
  await st.close();
  eq(await everyTopic(desk), 200, 'every topic chosen again (the topic opened above was kept as the choice)');
  const all = await open(desk, '/words/it-en/study', 'lowest 4, everything');
  const r = await studied(all);
  assert(r && !/^solo:/.test(r.sentence || ''), 'the other words are studied, from translated sentences: ' + (r && r.unit));
  await all.close();
  const back = await pairPage(desk);
  await setting(back, 'lowest_source', '6');
  await back.close();
}

console.log('e) sentences of the older format: they open, and the page offers to get them again');
{
  // (everything above was studied from a pack made from these very sentences, of the older format)
  const pair = await open(desk, '/words/it-en/', 'pair it-en, old sentences');
  await pair.waitForSelector('[data-status]');
  assert(await pair.locator('[data-pack-state="current"]').isVisible(), 'the sentences open: the pack made from them is ready');
  const old = pair.locator('[data-corpus-old]');
  assert(await old.isVisible(), 'and says they are of an older kind');
  await pair.locator('[data-get-again]').click();
  const sheet = pair.locator('.wd-sheet, [role="dialog"]').last();
  await sheet.locator('[data-dl]').waitFor();
  eq(await sheet.locator('[data-dl]').innerText(), '13 MB', 'the size is said first (the stand-in\'s 12 MiB, in MB as Settings says it)');
  assert(/3\sMB/.test(await sheet.locator('[data-solo-size]').innerText()), 'and the part that is sentences with no translation');
  assert(/again/i.test(await sheet.innerText()), 'the sheet is the getting again');
  await shot(pair, 'e-get-again-sheet');
  await getGo(pair);
  await offerGone(pair, 'the offer gone once the sentences are new');
  eq(await pair.locator('[data-corpus-old]').count(), 0, 'got again: the offer is gone');
  await pair.close();
}

console.log('h) the offer goes, whatever happened to the page while the sentences came');
{
  const JOBS = '**/lookup/api/corpora';
  const older = async () => {
    // (the pack's own build, which the last get started, over first: it reads the file)
    await until(async () => !/running|waiting/.test((((await (await fetch(B + '/words/api/build?code=it&gloss=en')).json()).build) || {}).state || ''),
      'the pack\'s build over', {ms: 60000});
    const o = await run(PY, ['-c', OLDER, 'x', TMP]);
    if (o.code) throw Error('the sentences could not be made older:\n' + o.err);
  };
  const sheetOpen = async page => {
    await page.locator('[data-get-again]').click();
    await page.locator('.wd-sheet [data-get-go]').waitFor();
  };
  for (const [nth, how] of [[1, 'the first question'], [2, 'the second question']]) {
    await older();
    const page = await open(desk, '/words/it-en/', 'pair it-en, ' + how + ' lost');
    await page.locator('[data-corpus-old]').waitFor();
    await sheetOpen(page);
    let asked = 0;
    await page.route(JOBS, r => ++asked === nth ? r.abort('connectionreset') : r.continue());
    await getGo(page);
    await offerGone(page, how + ' how far the job is got no answer: the offer goes all the same');
    assert(asked > nth, how + ' how far it is got no answer, and was asked again: the offer is gone');
    await page.close();
    lostOnPurpose('pair it-en, ' + how + ' lost', 1);
  }
  {
    // (the page is told a build of the pack runs, until the sheet is open; then that it is over: it draws itself again)
    await older();
    const page = await desk.newPage();
    watch(page, 'pair it-en, drawn again under the sheet');
    let building = true;
    await page.route('**/words/api/state?*', async r => {
      const got = await r.fetch(), s = await got.json();
      if (building) s.build = {id: 'x', state: 'running', line: 'Building', done: 0, total: 0, missing: {}};
      await r.fulfill({response: got, json: s});
    });
    await page.route('**/words/api/build?*', r => building ? r.fulfill({json: {ok: true, build: {id: 'x', state: 'running', line: 'Building'}}}) : r.continue());
    await page.goto(B + '/words/it-en/');
    await page.locator('[data-corpus-old]').waitFor();
    await sheetOpen(page);
    await page.locator('[data-corpus-old]').evaluate(e => { e.dataset.before = '1'; });
    building = false;
    await until(() => page.evaluate(() => { const e = document.querySelector('[data-corpus-old]'); return !!e && !e.dataset.before; }),
      'the page drawn again under the open sheet', {ms: 15000});
    await getGo(page);
    await offerGone(page, 'the page drawn again under the open sheet: the offer goes all the same');
    eq(await page.locator('[data-corpus-old]').count(), 0, 'pressed in a sheet opened before the page was drawn again: the offer is gone');
    await page.close();
  }
  {
    await older();
    const page = await desk.newPage();
    watch(page, 'pair it-en, ended before the first look');
    let let_go, held = new Promise(ok => { let_go = ok; });
    await page.route(JOBS, async r => { await held; await r.continue(); });
    await page.goto(B + '/words/it-en/');
    await page.locator('[data-corpus-old]').waitFor();
    const post = (path, body) => fetch(B + path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}).then(r => r.json());
    const from = Date.now() / 1000;
    eq((await post('/lookup/api/getcorpus', {code: 'it', gloss: 'en'})).ok, true, 'asked for from another page');
    await until(async () => { const j = ((await post('/lookup/api/corpora', {})).jobs || {})['it-en']; return j && !j.running && j.started > from; },
      'the sentences got', {ms: 20000});
    assert(await page.locator('[data-corpus-old]').isVisible(), 'this page still says what it was drawn from');
    let_go();
    await offerGone(page, 'the job ended before the first look: the offer goes all the same');
    eq(await page.locator('[data-corpus-old]').count(), 0, 'the job ended between the page\'s state and its first look: the offer is gone');
    await page.close();
  }
}

console.log('i) the page\'s other downloads are followed the same way');
{
  // a dictionary, a frequency list, a list of sounds and a translation model, all being got as the page opens: the
  // first question about each gets no answer, the second says it runs, the third that it ended; each offer then goes.
  // The four jobs are answered here (what is tried is the page), over the pair's real state with the four offered
  const K = {dict: {door: 'dicts', get: '[data-wd-dict-get]'}, freq: {door: 'freq', get: '[data-wd-freq-get]'},
    sounds: {door: 'sounds', get: '[data-wd-sounds-get]'}, model: {door: 'models', get: '[data-wd-mach-get]'}};
  for (const k of Object.values(K)) Object.assign(k, {asked: 0, got: false});
  const page = await desk.newPage();
  watch(page, 'pair it-en, four downloads');
  await page.route('**/words/api/state?*', async r => {
    const res = await r.fetch(), s = await res.json();
    s.dict_plan = {again: !K.dict.got, plan: {download: 1}};
    s.freq = K.freq.got ? {have: true, words: 5} : {available: true, plan: {download: 1}};
    s.sound_lists = [{key: 'x', name: 'A list of sounds', have: !!K.sounds.got, words: 5}];
    s.machine = Object.assign({name: 'A translator', source: '', licence: '', reliability: '', plan: {download: 1}}, s.machine, {have: !!K.model.got});
    await r.fulfill({response: res, json: s});
  });
  for (const [name, k] of Object.entries(K)) await page.route('**/lookup/api/' + k.door, r => {
    if (++k.asked === 1) return r.abort('connectionreset');
    if (k.asked > 2 && !k.got) k.got = Date.now() / 1000;
    const job = k.got ? {running: false, finished: k.got} : {running: true, say: 'getting ' + name};
    return r.fulfill({json: {ok: true, jobs: {it: job, 'it-en': job}, job, freq: {have: !!k.got}, lists: [{key: 'x', have: !!k.got, job}]}});
  });
  await page.goto(B + '/words/it-en/');
  for (const [name, k] of Object.entries(K)) {
    await page.locator(k.get).waitFor({state: 'attached'});
    assert(true, name + ': offered');
  }
  for (const [name, k] of Object.entries(K)) {
    await until(async () => k.asked > 2 && !(await page.locator(k.get).count()), name + ': the offer gone once it is got', {ms: 20000});
    assert(true, name + ': one question lost on the way, and the offer goes once it is got');
  }
  await page.close();
  lostOnPurpose('pair it-en, four downloads', 4);
}

console.log('g) a pack the real builder made: horno, whose only usable sentences nobody translated');
{
  const pair = await open(desk, '/words/es-en/', 'pair es-en');
  await pair.waitForSelector('.wd-settings');
  await pair.locator('.wd-settings summary').click();
  const said = await pair.locator('[data-pack-state="current"]').innerText();
  assert(/sentences with no translation/.test(said), 'the real pack names the sentences with no translation: ' + said);
  await setting(pair, 'direction', 'production');
  await pair.close();
  for (const phone of [false, true]) {
    const ctx = phone ? await ctxOf(true) : desk;
    const where = phone ? 'in the app at 390px' : 'on the computer';
    if (phone) {
      const p2 = await open(ctx, '/words/es-en/', 'pair es-en ' + where);
      await p2.waitForSelector('.wd-settings');
      await p2.close();
    }
    const st = await open(ctx, '/words/es-en/study?topic=cooking', 'study horno ' + where);
    const r = await studied(st);
    eq([r && r.unit, r && r.form], ['horno', 1], where + ': horno, new, as a bank cloze');
    assert(/^solo:800[123]$/.test(r.sentence), where + ': from a sentence nobody translated: ' + r.sentence);
    eq(r.cue, ['oven'], where + ': cued by its meaning');
    assert(/The word means:(?![^]*oven)/.test(await st.locator('#study-stage .ex-prompt').innerText()) &&
           (await st.locator('#study-stage [data-wd-cue]').innerText()).trim() === 'oven', where + ': written where a translation would be');
    await tapsAll(st, where + ', bank cloze', true);
    if (phone) eq(await sideways(st), 0, where + ': nothing sideways');
    await shot(st, phone ? 'g-real-cloze-phone' : 'g-real-cloze-desk');
    await st.close();
    if (phone) await ctx.close();
  }
  const back = await open(desk, '/words/es-en/', 'pair es-en');
  await back.waitForSelector('.wd-settings');
  await back.locator('.wd-settings summary').click();
  await setting(back, 'direction', 'comprehension');
  await back.close();
  for (const phone of [false, true]) {
    const ctx = phone ? await ctxOf(true) : desk;
    const where = phone ? 'in the app at 390px' : 'on the computer';
    const st = await open(ctx, '/words/es-en/study?topic=cooking', 'meaning choice horno ' + where);
    const r = await studied(st);
    eq([r && r.unit, r && r.form, r && r.answer], ['horno', 5, 'oven'], where + ': horno, a meaning choice, its meaning the dictionary\'s');
    assert(/^solo:800[123]$/.test(r.sentence), where + ': from a sentence nobody translated');
    await tapsAll(st, where + ', meaning choice', true);
    if (phone) eq(await sideways(st), 0, where + ': nothing sideways');
    await shot(st, phone ? 'g-real-choice-phone' : 'g-real-choice-desk');
    await st.close();
    if (phone) await ctx.close();
  }
}

console.log('f) nothing went wrong');
eq(errors, [], 'no page error');
eq(srv.log().match(/Traceback[^]*/)?.[0] || '', '', 'no traceback from the server');
} catch (e) {
  failure = e;
} finally {
  await browser?.close();
  try { await srv.stop(); } catch (e) { failure = failure || e; }
  const configAfter = (await run(PY, ['-c', OWN])).out;
  if (configAfter !== configBefore && !failure) failure = Error('FAIL: the checkout\'s config/ changed');
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
if (failure) { console.log(failure.message || failure); failed(String(failure.message || failure)); }
done();

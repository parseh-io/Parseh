// SPDX-License-Identifier: GPL-3.0-or-later
import {chromium} from 'npm:playwright-core@1.52.0';
import {gearOpen, gearClose, gearRow} from './lib/gear_driver.mjs';
// THE GUIDE'S PICTURES, retaken from the real pages (a0.5.0).
//
// Run (from the checkout, with the toolchain of tests/ on the path):
//   CHROME_BIN=/path/to/chrome PARSEH_PYTHON=python3 GUIDE_SHOTS_WRITE=1 deno run --allow-all tests/guide_shots.mjs
//   GUIDE_SHOTS_ONLY=reader,gear-reader   retakes only those pictures (the keys of FILES below)
//   GUIDE_SHOTS_OUT=<dir>                 saves into <dir>/<section>/shots/ (and keeps them) instead of html-guide/markdown/
//   GUIDE_SHOTS_LIST=1                    prints the names and stops
// Then compile the guide again (python3 html-guide/build.py): site/ holds the pictures too.
//
// WITHOUT GUIDE_SHOTS_WRITE (or GUIDE_SHOTS_OUT) IT SAVES NOTHING OF THE GUIDE'S.  Every tests/*.mjs is run by
// release step 1 and a run of the suites leaves the checkout as it found it, so by default the pictures go to a
// folder of their own that is removed at the end, and the run is the check that each picture can still be taken
// (it ends with a failing status when one cannot).  Retaking the guide's own pictures is something a person asks for.
//
// WHAT IT DOES.  It boots the REAL hub (serve.main) on a temporary toolbox, the one tests/mobile_harness.py builds
// for tests/mobile_pages.mjs and tests/gear_reader.mjs (the fixture editions of six languages, a narrated English
// book with its film, three exercise decks), adds what the pictures need (a Persian video with a film to play, a
// small Persian dictionary, studio documents that link to each other, flags to review later), and drives the pages
// in a real Chromium the way the suites do: a mouse at a computer's size, a finger at a phone's.  Nothing is drawn by
// hand: every picture is a screenshot of a page a person would meet, in the light colours, at 1x, and only what the
// person is to look at is kept (a clip).  Nothing of the checkout's config/, books/, youtube/ or exercises/ is read or
// written: it all lives in the temporary tree, which is removed at the end.
//
// A PICTURE THAT DOES NOT MATCH THE SENTENCE BESIDE IT IS A BUG OF THE PICTURE: look at every file this saves before
// the guide is compiled.
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const WRITE = !!Deno.env.get('GUIDE_SHOTS_WRITE');
const KEEP = WRITE || !!Deno.env.get('GUIDE_SHOTS_OUT');
const OUT = Deno.env.get('GUIDE_SHOTS_OUT') || (WRITE ? `${root}/html-guide/markdown` : await Deno.makeTempDir({prefix: 'parseh-guide-shots-out-'}));
const ONLY = (Deno.env.get('GUIDE_SHOTS_ONLY') || '').split(',').filter(Boolean);
const td = new TextDecoder();
const sleep = ms => new Promise(r => setTimeout(r, ms));
const run = async (args, opts = {}) => {
  const o = await new Deno.Command(args[0], {args: args.slice(1), stdout: 'piped', stderr: 'piped', ...opts}).output();
  if (!o.success) throw Error(td.decode(o.stderr) || td.decode(o.stdout));
  return td.decode(o.stdout);
};
const py = (code, ...args) => run([PY, '-c', code, ...args]);

/* ------------------------------------------------------------------ the pictures: name -> where it is saved */
const FILES = {
  // the book's reader
  'reader':            'books/shots/reader.png',                         // the header and a few chunks
  'reader-switch':     'lookup-and-languages/shots/reader-switch.png',   // gloss, hover, dictionary
  'gear-reader':       'getting-started/shots/gear-reader.png',          // the gear open on a book, wide
  'gear-reader-phone': 'getting-started/shots/gear-reader-phone.png',    // the sheet on a phone: the list of themes
  'gear-reader-phone-theme': 'getting-started/shots/gear-reader-phone-theme.png',  // and one theme on stage (Text)
  'gear-zoom':         'getting-started/shots/gear-zoom.png',            // the Zoom group, the page at 150 %
  'levels-names':      'books/shots/levels-names.png',                   // the Levels rows, one level renamed
  'diacritics-on':     'books/shots/diacritics-on.png',                  // a Persian line with its marks ...
  'diacritics-off':    'books/shots/diacritics-off.png',                 // ... and without
  'reader-flow':       'books/shots/reader-flow.png',                    // the chunks side by side, their vocabulary under them
  // the video's player
  'player':            'videos/shots/player.png',
  'gear-player':       'getting-started/shots/gear-player.png',
  'player-below':      'videos/shots/player-below.png',                  // the glosses under the line, a book's chunks level
  'player-flow':       'videos/shots/player-flow.png',                   // ... and its phrases side by side, each over its gloss
  'moving-text':       'videos/shots/moving-text.png',                   // "move text": the card by a word, the words it would move lit
  // the studio's pages
  'doc-linked':        'studio/shots/linked-from.png',                   // a document, its bars, its drawer
  'gear-document':     'getting-started/shots/gear-document.png',
  'gear-deck':         'getting-started/shots/gear-deck.png',
  // the hub
  'editor':            'studio/shots/editor.png',
  'add-exercise':      'dialect-exercises/shots/add-exercise.png',       // Exercises ▾ → Add exercise…: the grid of the seventeen activities
  'follow-up':         'dialect-exercises/shots/follow-up.png',          // a follow-up half-way: Step 2 of 3, the first step checked and locked
  'studio-library':    'studio/shots/library.png',                       // the studio's library: its bar, the filters, the row of the documents shown, the cards
  'studio-library-menus': 'studio/shots/library-menus.png',              // ... and its bar with the menu Open / import ▾ open (taken by 'studio-library')
  'open-file':         'studio/shots/open-file.png',                     // "Open a file…": the file browser, a Markdown file chosen
  'open-file-bar':     'studio/shots/open-file-bar.png',                 // a file's page: the bar says what the file holds
  'open-file-format':  'studio/shots/open-file-format.png',              // what a Markdown file cannot hold: the zip beside it, or the text only
  'own-tab':           'studio/shots/own-tab.png',                       // the preview in a tab of its own: the finished page and its strip
  'study-gif':         'exercises/shots/study.gif',                      // a card turned over, rated, and the next
  // Settings -> Reading help, with a shelf of dictionaries, sentences and models (a hub of its own, see READING_HELP)
  'reading-help':      'lookup-and-languages/shots/reading-help.png',    // the top: the space, and what Parseh glosses Persian with
  'reading-help-translators': 'lookup-and-languages/shots/reading-help-translators.png',   // a pair's translators, one of the two here
  // the pages of the doors
  'library':           'books/shots/library.png',                        // the Books page: the chips and a card per book
  'decks':             'exercises/shots/decks.png',                      // the Exercises page, the first deck's ⋯ menu open
  // the hub
  'hub':               'getting-started/shots/hub.png',
  'text':              'texts/shots/text.png',                           // the Texts shelf: a text glossed, one chunk's sheet open
  'hub-later':         'getting-started/shots/hub-later.png',            // the Review later door
  'hub-words':         'words/shots/hub-words.png',                      // the Words door (a0.8.0)
  'words-pair':        'words/shots/words-pair.png',                     // a pair's page: the pack ready, Study, the levels
  'words-keep':        'words/shots/words-keep.png',                     // the card Backup and export, with a set to export
  'words-your-books':  'words/shots/words-your-books.png',               // the card Your books and videos, open
  'words-needs':       'words/shots/words-needs.png',                    // the card What this deck needs, open
  'hub-foot':          'getting-started/shots/hub-foot.png',             // the foot: the addresses, the version, the three links
  'modes-gif':         'getting-started/shots/modes.gif',                // a phone's hub: Mobile, the colours, Browser
  'dictionary-sheet':  'getting-started/shots/dictionary-sheet.png',     // a phone's dictionary sheet: a book and a video
  'later-hub':         'books/shots/later-hub.png',                      // the Review later page
  'later-cloud':       'books/shots/later-cloud.png',                    // the gloss cloud with its review later button
  'later-marks':       'books/shots/later-marks.png',                    // two chunks flagged, the dotted line
  'later-panel':       'books/shots/later-panel.png',                    // the list beside the book, on a computer
  'later-phone':       'books/shots/later-phone.png',                    // the list as a sheet, on a phone
  'later-player':      'videos/shots/later-player.png',                  // a video: two phrases flagged, the list on the right
  // the Working… panel, over the hub, while a bundle is being uploaded (these two go last: the upload is aborted after them)
  'working-hub':       'getting-started/shots/working-hub.png',          // on a computer
  'mobile-hub-working': 'reference/shots/mobile-hub-working.png',        // on a phone, in Mobile mode
};
const wanted = name => !ONLY.length || ONLY.includes(name);
if (Deno.env.get('GUIDE_SHOTS_LIST')) { console.log(Object.keys(FILES).join('\n')); Deno.exit(0); }
const saved = [], failed = [];
async function save(page, name, clip) {
  const file = `${OUT}/${FILES[name]}`;
  await Deno.mkdir(file.replace(/\/[^/]*$/, ''), {recursive: true});
  const target = clip && typeof clip.screenshot === 'function' ? clip : null;
  if (target) await target.screenshot({path: file});
  else await page.screenshot({path: file, ...(clip ? {clip} : {})});
  saved.push(FILES[name]);
  console.log('  saved', FILES[name]);
}

/* ------------------------------------------------------------------ the toolbox */
const WORK = await Deno.makeTempDir({prefix: 'parseh-guide-shots-'});
const MADE = JSON.parse((await run([PY, 'tests/mobile_harness.py', 'build', WORK])).trim().split('\n').pop());
const READERS = MADE.readers;
const FAVID = 'fA6bK2mQ8sT';                                       // the Persian fixture video, "at the greengrocer's"

// A Persian video with a film to play (tests/fixtures/videos), and what the dictionary will answer for it
await py(String.raw`
import shutil, subprocess, sys
from pathlib import Path
work, vid = Path(sys.argv[1]), sys.argv[2]
src = Path('tests/fixtures/videos/persian') / vid
dst = work / 'root' / 'youtube' / 'videos' / 'persian' / vid
shutil.copytree(src, dst, ignore=shutil.ignore_patterns('parts'))
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc=duration=40:size=640x360:rate=10',
                '-f', 'lavfi', '-i', 'sine=frequency=330:duration=40', '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                '-c:a', 'aac', str(dst / 'media.mp4')], check=True)
`, WORK, FAVID);

// one entry for a word, its senses one to a line (lib/lookup.py)
const DICTS = {fa: [
  ['هیچ', 'hič', 'det', 'no, none\nnothing\nnot any'], ['جا', 'jā', 'noun', 'place\nroom, space\nseat'],
  ['دنیا', 'donyā', 'noun', 'world\nthe earth\nlife'], ['سیب', 'sib', 'noun', 'apple\napple tree'],
  ['چند', 'čand', 'det', 'how many\nhow much\nsome'], ['است', 'ast', 'verb', 'is\nthere is']]};
const SERVE = String.raw`
import json, os, sys
from pathlib import Path
tmp, port = Path(sys.argv[1]), int(sys.argv[2])
repo = Path.cwd()
sys.path[:0] = [str(repo / p) for p in ('markdown/exlex', 'markdown/app', 'youtube/lib', 'lib', 'tests', '.')]
import lookup, corpus, getmt, decomposition
# WHAT THE READING-HELP PAGE FINDS: by default nothing but a small Persian dictionary; with the second argument (the page's own
# picture, 'reading-help') a shelf of installed things in a folder of their own, so that no other picture meets them --
# {"tag": the folder suffix, "dict": {code: {meta, older}}, "corpus": [...], "mt": [...], "packs": {source: manifest}, "engine": true}
extra = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
tag = extra.get('tag', '')
lookup.DICT_DIR = str(tmp / ('dict' + tag))
corpus.CORPUS_DIR = str(tmp / ('corpus' + tag if tag else 'nocorpus'))
getmt.MT_DIR = str(tmp / ('mt' + tag if tag else 'nomt'))
getmt.ENGINE_DIR = str(tmp / ('mt' + tag if tag else 'nomt') / 'engine')
decomposition.DATA_DIR = tmp / ('components' + tag)
os.makedirs(lookup.DICT_DIR, exist_ok=True)
for code, rows in json.loads(sys.argv[3]).items():
    c = lookup.create(lookup.path_for(code))
    for head, translit, pos, sense, *forms in rows:
        cur = c.execute("INSERT INTO entry (headword, translit, pos, sense) VALUES (?,?,?,?)", (head, translit, pos, sense))
        for form in [head] + forms:
            c.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (form, cur.lastrowid, ''))
    about = (extra.get('dict') or {}).get(code, {})
    meta = {'lang': code, 'source': 'a test dictionary', 'licence': 'none'}
    meta.update(about.get('meta') or {})
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)", list(meta.items()))
    if about.get('older'):
        c.execute("DROP INDEX IF EXISTS form_entry_ix")        # what a dictionary of an older Parseh lacks (lookuppage.older)
    c.commit()
    c.close()
for row in extra.get('corpus') or []:
    c = corpus.create(corpus.path_for(row['code'], row['gloss']))
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)", list(row['meta'].items()))
    c.commit()
    c.close()
for row in extra.get('mt') or []:
    d = Path(getmt.path_for(row['code'], row['gloss']))
    d.mkdir(parents=True, exist_ok=True)
    (d / 'meta.json').write_text(json.dumps(row['meta']))
    with open(d / 'model.bin', 'wb') as f:
        f.truncate(row['bytes'])                              # a sparse file: it weighs what the page says and takes no room
if extra.get('translators'):                                  # the translators that read a pair here, by their modules
    import glosstranslate, translators
    for pid in extra['translators']:
        translators.get(pid).available = lambda a, b: (a, b) == ('fa', 'en')
        translators.get(pid).size = lambda a, b: 411_000_000
        translators.get(pid).about = lambda a, b: {'built': '2026-12-20'}
if extra.get('engine'):
    Path(getmt.ENGINE_DIR).mkdir(parents=True, exist_ok=True)
    for name in getmt.ENGINE_FILES:
        (Path(getmt.ENGINE_DIR) / name).write_text('//')
for source, manifest in (extra.get('packs') or {}).items():
    import sqlite3
    Path(decomposition.DATA_DIR).mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(decomposition.path_for(source))
    con.execute('CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)')
    con.execute('INSERT INTO meta VALUES (?, ?)', ('manifest', json.dumps(manifest)))
    con.commit()
    con.close()
import openfile
openfile.OPEN_DIR = tmp / 'open'          # the working copies of files opened from the computer: never markdown/open/
# the places the file browser starts from, as a plain computer has them: this one's own drives are not for a picture
openfile.places = lambda: [{'name': n, 'path': '/tmp/ana' + ('' if n == 'Home' else '/' + n)} for n in ('Home', 'Desktop', 'Documents', 'Downloads')] + [{'name': 'Computer', 'path': '/'}]
# THE WORDS DOOR (a0.8.0): an Italian-English practice pack, tests/words_fixture.py's, where the harness points the
# door (tmp/corpus: cardkit_harness.serve_it sets corpus.CORPUS_DIR and wordpack.CORPUS_DIR there), with no
# corpus beside it -- a pack alone is what the door studies from, and the pair's page then offers no download
if not tag:
    import words_fixture
    os.makedirs(tmp / 'corpus', exist_ok=True)
    if not (tmp / 'corpus' / 'it-en.words.db').exists():
        words_fixture.italian(str(tmp / 'corpus' / 'it-en.words.db')).close()
import mobile_harness
import serve
serve.words_own_start()                 # the decks follow the shelf, as in a Parseh that is running
mobile_harness.serve_it(tmp, port)
`;
// a hub whose own process binds its port first and keeps it (tests/lib/bindfree.py, THE PORT HELD) -> {proc, port}
async function hubOf(tree, ...more) {
  const portfile = await Deno.makeTempFile({prefix: 'parseh-guide-port-'});
  const proc = new Deno.Command(PY, {args: ['tests/lib/bindfree.py', portfile, '-c', SERVE, tree, '{port}', ...more.map(m => JSON.stringify(m))],
                                     env: {PARSEH_BIND_HOLD: '1'}, stdout: 'null', stderr: 'null'}).spawn();
  let port = 0;
  for (const t = Date.now(); !(port = Number(await Deno.readTextFile(portfile)));) {
    if (Date.now() - t > 60000) throw Error('the hub bound no port');
    await sleep(50);
  }
  await Deno.remove(portfile);
  return {proc, port};
}
const {proc: hub, port} = await hubOf(WORK, DICTS);
const B = `http://127.0.0.1:${port}`;
for (const t = Date.now();;) {
  try { const r = await fetch(B + '/'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
  if (Date.now() - t > 60000) throw Error('the hub did not start');
  await sleep(250);
}
const post = (path, data) => fetch(B + path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)});

// the studio's documents: a lesson and two that point at it (the "Linked from" drawer), and a deck of flashcards
const LESSON = `---
title: Verbs of motion
subtitle: [رفتن]{tl} and [آمدن]{tl}, and the verbs built on them
target: fa
---

Notes for the second lesson

Two verbs carry most of the movement in Persian: [رفتن]{tl} = *to go* and [آمدن]{tl} = *to come*.

:::exercise flashcard
card-type: vocab
target: [رفتن]{tl}
transliteration: raftan
meaning: to go
context: [من هر روز به خانه می‌روم.]{tl}
:::
`;
const LINKER = (title, text) => `---\ntitle: ${title}\ntarget: fa\n---\n\n${text}\n`;
const makeDoc = async (md, tags) => (await (await post('/studio/api/docs', {markdown: md, tags})).json()).meta.id;
const lessonId = await makeDoc(LESSON, ['grammar', 'verbs']);
// a follow-up about a sentence at a bar (the one the guide's own page shows live), for the picture of a chain half-way
const FOLLOW_UP = `---
title: At the bar
target: it
---

:::exercise follow-up
prompt: At the bar a customer says: [Buongiorno! Un cappuccino e un cornetto, per favore.]{tl} Answer about it, one question at a time.
explanation-correct: You followed the whole order.
explanation-incorrect: Read the sentence once more, slowly: a drink first, then a pastry.
::::exercise single-choice
prompt: What does the customer ask for first?
- [x] [un cappuccino]{tl}
- [ ] [un cornetto]{tl}
- [ ] [il conto]{tl}
explanation-correct: [Un cappuccino]{tl}, a coffee with milk; the pastry comes second.
::::
::::exercise true-false
prompt: Now that you know what was ordered, decide.
- [Un cornetto]{tl} is something to eat. => true
- [Per favore]{tl} means *thank you*. => false
explanation-correct: [Per favore]{tl} is *please*; *thank you* is [grazie]{tl}.
::::
::::exercise fill-blanks
prompt: Order for yourself, with the words you have just read.
content-direction: target
text: [Buongiorno! Un [[drink]] e un [[food]], per favore.]{tl}
- [drink] [cappuccino]{tl}
- [food] [cornetto]{tl}
- [ ] [conto]{tl}
::::
:::
`;
const followUpId = await makeDoc(FOLLOW_UP, []);
await makeDoc(LINKER('Everyday questions', 'For the verb [رفتن]{tl}, see [the verbs of motion](doc:Verbs of motion) first.'), []);
await makeDoc(LINKER('Travel phrases', 'The verbs in these phrases are explained in [Verbs of motion](doc:Verbs of motion).'), []);
// A PERSON'S OWN FOLDER, for the pictures of "Open a file…": notes kept where the person keeps them, not in Parseh.  Under a
// short, plain path so that the pictures show a place a reader would recognise, removed at the end.
const MINE = '/tmp/ana/Documents/Persian notes';
await Deno.mkdir(`${MINE}/Old drafts`, {recursive: true});
await Deno.mkdir('/tmp/ana/Desktop', {recursive: true});
await Deno.mkdir('/tmp/ana/Downloads', {recursive: true});
await Deno.writeTextFile(`${MINE}/Verbs of motion.md`, LESSON);
await Deno.writeTextFile(`${MINE}/Greetings.md`, '---\ntitle: Greetings\ntarget: fa\n---\n\n[سلام]{tl} = *hello*.\n');
await Deno.writeTextFile(`${MINE}/Old drafts/Numbers.md`, '---\ntitle: Numbers\ntarget: fa\n---\n\nTo do.\n');
await py(String.raw`
import sys, zipfile
with zipfile.ZipFile(sys.argv[1] + '/Class worksheet.zip', 'w') as z:
    z.writestr('worksheet.md', '---\ntitle: Class worksheet\ntarget: fa\n---\n\nFill in the blanks.\n')
    z.writestr('README.txt', 'Handed out in week 3.\n')
`, MINE);
await Deno.writeTextFile(`${MINE}/shopping.pdf`, '%PDF-1.4\n');
const deckPath = (await (await post('/exercises/api/decks', {name: 'Everyday Persian', lang: 'fa'})).json()).deck.path;
for (const markdown of [
  ':::exercise flashcard\ncard-type: vocab\ntarget: [خداحافظ]{tl}\ntransliteration: xodāhāfez\nmeaning: goodbye\n:::',
  ':::exercise flashcard\ncard-type: vocab\ntarget: [سلام]{tl}\ntransliteration: salām\nmeaning: hello\ncontext: [سلام، حال شما چطور است؟]{tl}\n:::',
  ':::exercise flashcard\ncard-type: vocab\ntarget: [کتاب]{tl}\ntransliteration: ketāb\nmeaning: book\n:::',
]) { const r = await post(`/exercises/api/decks/${deckPath}/items`, {markdown}); if (!r.ok) throw Error(await r.text()); }

// what a person has flagged to review later, put in by the door the pages use (lib/later.py): two chunks of a Persian
// book, one of a Persian video, one of an English book
const bookTitle = async path => JSON.parse(await Deno.readTextFile(`${WORK}/root/books/${path}/book.json`)).title_latin || '';
async function seedFlags() {
  const FA = '/books/persian/mini-fa/reader/', EN = '/books/english/mini-en/reader/', at = Date.now() / 1000;
  const faTitle = await bookTitle('persian/mini-fa'), enTitle = await bookTitle('english/mini-en');
  const add = (record, ago) => ({op: 'add', record: {by: 'Linux computer · Chrome', glossLang: 'en', at: at - ago, ...record}});
  const ops = [
    add({id: `later:book:${FA}:1.1-1ac09deff425:0:q1a`, kind: 'book', ref: FA, lang: 'fa', title: faTitle,
         where: {sub: '1.1-1ac09deff425', k: 0, para: '1:1', label: '1.1', chapter: '1', t: null},
         text: 'هیچ جایِ دُنیا', tr: 'hič jā-ye donyā', en: 'nowhere in the world', voc: 'جا jā place, + ezafe -ye',
         sentence: 'هیچ جایِ دُنیا تَروُ خُشک را مِثلِ ایران با هَم نِمی سوزانَند.'}, 3 * 3600),
    add({id: `later:book:${FA}:1.1-1ac09deff425:3:q1b`, kind: 'book', ref: FA, lang: 'fa', title: faTitle,
         where: {sub: '1.1-1ac09deff425', k: 3, para: '1:1', label: '1.1', chapter: '1', t: null},
         text: 'نِمی سوزانَند.', tr: 'nemi-suzānand', en: 'do they burn', voc: 'سوزاندن suzāndan · to burn (something)',
         sentence: 'هیچ جایِ دُنیا تَروُ خُشک را مِثلِ ایران با هَم نِمی سوزانَند.'}, 3 * 3600 - 60),
    add({id: `later:video:${FAVID}:12:2:q1c`, kind: 'video', ref: FAVID, lang: 'fa', title: 'در میوه‌فروشی',
         where: {start: 12, j: 1, text: 'کیلویی سی هزار تومان، تازه آمده'},
         text: 'تازه آمده', tr: 'tāze āmade', en: 'just come in', voc: 'تازه tāze fresh, newly · آمده āmade come'}, 26 * 3600),
    add({id: `later:book:${EN}:1.1-aa11bb22cc33:1:q1d`, kind: 'book', ref: EN, lang: 'en', title: enTitle,
         where: {sub: '1.1-aa11bb22cc33', k: 1, para: '1:1', label: '1.1', chapter: '1', t: 4.2},
         text: 'wound the clock', en: 'gave the clock its weekly winding'}, 5 * 86400),
  ];
  const r = await post('/__later', {by: 'the guide', ops});
  if (!r.ok) throw Error('the flags were refused: ' + await r.text());
}
// the panel scrolled so that a group's own name is at its top (the head of the panel stays where it is)
async function scrollGroup(page, id) {
  await page.evaluate(id => {
    const b = document.querySelector('.pg-panel .pg-body'), g = document.querySelector(`.pg-panel [data-pg-group="${id}"]`);
    if (b && g) b.scrollTop += g.getBoundingClientRect().top - b.getBoundingClientRect().top - 2;
  }, id);
  await sleep(200);
}

async function resetPrefs() {
  const at = Date.now() / 1000, keys = {bk_rate: '1', bk_gap: '0', bk_skip: '10', bk_stopbnd: '0', bk_cont: '1', parseh_theme: 'auto'};
  for (const c of ['fa', 'ar', 'it', 'ja', 'fr', 'de', 'tr', 'en', 'hi', 'es', 'zh'])
    for (const k of ['vocal', 'chunks', 'bare', 'alt', 'aloud']) keys[`bk_lvl:${c}:${k}`] = '';
  const settings = {};
  for (const [k, v] of Object.entries(keys)) settings[k] = {v, at};
  const r = await post('/__prefs', {by: 'the guide', settings});
  await r.body?.cancel();
  await sleep(60);
}

async function flagChunks(page, which, how = 'flag') {
  for (const k of which) {
    const row = page.locator('main .row .fa').nth(k);
    await row.scrollIntoViewIfNeeded();
    await row.hover();
    await sleep(350);
    if (how === 'flag') await page.locator('.later-flag').first().click();
    else await page.keyboard.press('l');
    await sleep(500);
    await page.mouse.move(2, 2);
    await sleep(300);
  }
  // the line that says it was flagged goes by itself
  await sleep(4500);
}

// the flags too go back to none before every picture: the key that flags a chunk takes the flag off one that has it,
// so what one picture flagged would be undone by the next
async function resetLater() {
  const j = await (await fetch(B + '/__later?all=1')).json();
  const ops = (j.items || []).filter(x => !x.gone).map(x => ({op: 'remove', id: x.id, at: (x.at || 0) + 0.001}));
  if (ops.length) { const r = await post('/__later', {by: 'the guide', ops}); await r.body?.cancel(); }
}

const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const DESK = w => ({viewport: {width: w, height: 800}});

// A BUNDLE BEING UPLOADED, held where the Working… panel shows it: a request to the books page's own door (/books/__upload) that
// has said it brings 8.7 MB and has brought 12% of it, and then waits -- a real request, held by the one thing a picture needs
// to stand still.  The bytes are not a bundle and are never read: the line is cut before they end.
async function uploading() {
  const total = 8_700_000, sent = 1_050_000, port = new URL(B).port;
  const conn = await Deno.connect({hostname: '127.0.0.1', port: +port});
  const head = `POST /books/__upload?name=mini-en-full.zip HTTP/1.1\r\nHost: 127.0.0.1:${port}\r\nContent-Type: application/zip\r\n` +
               `Content-Length: ${total}\r\nReferer: ${B}/books/\r\nConnection: close\r\n\r\n`;
  await conn.write(new TextEncoder().encode(head));
  await conn.write(new Uint8Array(sent));
  for (const t = Date.now();;) {
    const j = await (await fetch(B + '/__activity')).json();
    const e = (j.running || [])[0];
    if (e && e.total === total && e.done >= sent * .9) break;
    if (Date.now() - t > 20000) throw Error('the upload never showed: ' + JSON.stringify(j.running));
    await sleep(200);
  }
  return {end: async () => {
    try { conn.close(); } catch (_) {}                           // the line is cut: the server drops what it had
    for (const t = Date.now(); Date.now() - t < 20000;) {
      const j = await (await fetch(B + '/__activity')).json();
      if (!(j.running || []).length) break;
      await sleep(300);
    }
  }};
}
const PHONE = {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, deviceScaleFactor: 1};
async function context(opts, seed = {}) {
  const ctx = await browser.newContext(opts);
  ctx.touch = !!opts.hasTouch;
  // the device's own settings, put in before the first page is drawn, once (what a person set earlier)
  await ctx.addInitScript(s => {
    try {
      if (localStorage.getItem('__shots_seed')) return;
      localStorage.setItem('__shots_seed', '1');
      for (const [k, v] of Object.entries(s)) localStorage.setItem(k, v);
      if (s.parseh_mode) document.cookie = 'parseh_mode=' + s.parseh_mode + '; Path=/; SameSite=Lax; Max-Age=31536000';
    } catch (e) {}
  }, seed);
  return ctx;
}
const hit = async (page, sel) => { const l = typeof sel === 'string' ? page.locator(sel).filter({visible: true}).first() : sel; if (page.touch) await l.tap(); else await l.click(); };
async function newPage(ctx, size) {
  const page = await ctx.newPage();
  page.touch = ctx.touch;
  if (size) await page.setViewportSize(size);
  page.on('pageerror', e => console.log('PAGE ERROR', e.message));
  return page;
}
async function openReader(ctx, code, size) {
  const page = await newPage(ctx, size);
  await page.goto(B + READERS[code], {waitUntil: 'load'});
  await page.waitForSelector('[data-parseh-gear]', {state: 'attached', timeout: 15000});
  await sleep(500);
  if (await page.$('.pf-bar')) await hit(page, '.pf-stay');
  await page.evaluate(() => document.fonts.ready);
  await sleep(200);
  return page;
}
async function openPlayer(ctx, size) {
  const page = await newPage(ctx, size);
  await page.goto(`${B}/youtube/v/${FAVID}/`, {waitUntil: 'load'});
  await page.waitForSelector('[data-parseh-gear]', {state: 'attached', timeout: 15000});
  await page.waitForSelector('#segs .seg', {timeout: 15000});
  await page.evaluate(() => document.fonts.ready);
  await sleep(600);
  return page;
}
const box = (page, sel) => page.evaluate(sel => { const r = document.querySelector(sel).getBoundingClientRect(); return {x: r.x, y: r.y, width: r.width, height: r.height}; }, sel);
const grow = (b, d) => ({x: Math.max(0, b.x - d), y: Math.max(0, b.y - d), width: b.width + 2 * d, height: b.height + 2 * d});

/* ------------------------------------------------------------------ the pictures */
const PICS = {
  async reader() {
    const ctx = await context(DESK(860));
    const page = await openReader(ctx, 'fa', {width: 860, height: 560});
    await save(page, 'reader');
    await ctx.close();
  },
  async 'reader-flow'() {
    // the device chose the layout earlier (bk_flow): the page arrives laid out, as it does for a person
    const ctx = await context(DESK(1000), {bk_flow: '1'});
    const page = await openReader(ctx, 'fa', {width: 1000, height: 640});
    await page.waitForSelector('main .pass.p2 > .fvoc');
    await sleep(300);
    await save(page, 'reader-flow');
    await ctx.close();
  },
  async 'reader-switch'() {
    const ctx = await context(DESK(1000));
    const page = await openReader(ctx, 'fa');
    await page.waitForSelector('#dictmode:not([hidden])', {timeout: 15000});
    await page.click('#dictmode');
    await sleep(300);
    const a = await box(page, '[data-toggle=nogloss]'), z = await box(page, '#dictmode');
    await save(page, 'reader-switch', {x: a.x - 8, y: a.y - 8, width: z.x + z.width - a.x + 16, height: a.height + 16});
    await ctx.close();
  },
  async 'gear-reader'() {
    const ctx = await context(DESK(1000));
    const page = await openReader(ctx, 'fa', {width: 1000, height: 760});
    await gearOpen(page);
    await save(page, 'gear-reader');
    await ctx.close();
  },
  async 'gear-reader-phone'() {
    const ctx = await context(PHONE, {parseh_mode: 'mobile'});
    const page = await openReader(ctx, 'fa');
    await gearOpen(page);
    await sleep(400);
    await save(page, 'gear-reader-phone');
    await ctx.close();
  },
  async 'gear-reader-phone-theme'() {
    const ctx = await context(PHONE, {parseh_mode: 'mobile'});
    const page = await openReader(ctx, 'fa');
    await gearOpen(page, 'text');
    await sleep(400);
    await save(page, 'gear-reader-phone-theme');
    await ctx.close();
  },
  async 'gear-zoom'() {
    const ctx = await context(DESK(1280), {parseh_zoom: '150'});
    const page = await openReader(ctx, 'fa', {width: 1280, height: 720});
    await gearOpen(page);
    await scrollGroup(page, 'zoom');
    await save(page, 'gear-zoom', {x: 400, y: 0, width: 880, height: 720});
    await ctx.close();
  },
  async 'levels-names'() {
    const ctx = await context(DESK(1000));
    const page = await openReader(ctx, 'fa', {width: 1000, height: 760});
    await gearOpen(page);
    const field = gearRow(page, 'levels').locator('input.pg-lvname').nth(2);
    await field.fill('Newspaper');
    await field.press('Enter');
    await sleep(800);
    await save(page, 'levels-names', gearRow(page, 'levels'));
    await ctx.close();
  },
  async 'diacritics-on'() {
    const ctx = await context(DESK(860));
    const page = await openReader(ctx, 'fa', {width: 860, height: 700});
    const line = async () => page.evaluate(() => {
      const rs = [...document.querySelectorAll('.p1')[0].querySelectorAll('.w')].flatMap(w => [...w.getClientRects()]);
      const x = Math.min(...rs.map(r => r.left)), y = Math.min(...rs.map(r => r.top));
      return {x: Math.max(0, x - 16), y: Math.max(0, y - 4), width: Math.min(860, Math.max(...rs.map(r => r.right)) + 16) - Math.max(0, x - 16),
              height: Math.max(...rs.map(r => r.bottom)) - y + 14};
    });
    const b = await line();
    await save(page, 'diacritics-on', b);
    await gearOpen(page);
    await gearRow(page, 'marks').locator('button.pg-switch').click();
    await sleep(300);
    await gearClose(page);
    await sleep(300);
    await save(page, 'diacritics-off', b);
    await ctx.close();
  },
  async player() {
    const ctx = await context(DESK(1000));
    const page = await openPlayer(ctx, {width: 1000, height: 625});
    await page.click('#sbs');
    await sleep(400);
    await page.evaluate(() => { ParsehPlayer.seek(12); ParsehPlayer.pause(); });
    await sleep(900);
    await page.locator('.seg[data-i="2"] .fa .w').nth(1).hover();
    await page.waitForSelector('#cloud', {state: 'visible', timeout: 8000});
    await sleep(400);
    await save(page, 'player');
    await ctx.close();
  },
  async 'player-below'() {
    const ctx = await context(DESK(1000));
    const page = await openPlayer(ctx, {width: 1000, height: 700});
    await page.click('#sbs');
    // the gear's row presses the page's own button, which the bar does not draw
    await page.evaluate(() => document.getElementById('below').click());
    await sleep(500);
    await page.evaluate(() => { ParsehPlayer.seek(12); ParsehPlayer.pause(); });
    await sleep(900);
    await save(page, 'player-below');
    await ctx.close();
  },
  async 'player-flow'() {
    const ctx = await context(DESK(1000));
    const page = await openPlayer(ctx, {width: 1000, height: 700});
    await page.click('#sbs');
    // the gear's rows press the page's own buttons, which the bar does not draw
    await page.evaluate(() => { document.getElementById('below').click(); document.getElementById('flow').click(); });
    await sleep(500);
    await page.evaluate(() => { ParsehPlayer.seek(12); ParsehPlayer.pause(); });
    await sleep(900);
    await save(page, 'player-flow');
    await ctx.close();
  },
  async 'moving-text'() {
    const ctx = await context(DESK(1000));
    const page = await openPlayer(ctx, {width: 1000, height: 560});
    await page.click('#sbs');
    await page.keyboard.press('m');
    await sleep(400);
    await page.locator('.seg[data-i="3"] .fa .wd').nth(1).click();     // «کیلو» of «دو کیلو می‌خواهم لطفا»
    await page.waitForSelector('#rfpop:not([hidden])');
    await page.hover('#rfpop .rfgo[data-edge="end"]');
    await sleep(400);
    await save(page, 'moving-text');
    await ctx.close();
  },
  async 'gear-player'() {
    const ctx = await context(DESK(1280));
    const page = await openPlayer(ctx, {width: 1280, height: 760});
    await gearOpen(page);
    await scrollGroup(page, 'watching');
    await save(page, 'gear-player', {x: 540, y: 0, width: 740, height: 760});
    await ctx.close();
  },
  async 'doc-linked'() {
    const ctx = await context(DESK(1280));
    const page = await newPage(ctx, {width: 1280, height: 560});
    await page.goto(`${B}/studio/doc/${lessonId}`, {waitUntil: 'load'});
    await page.waitForSelector('[data-parseh-gear]', {state: 'attached', timeout: 15000});
    await page.evaluate(() => document.fonts.ready);
    await sleep(500);
    await page.locator('button:has-text("Linked from")').first().click();
    await sleep(700);
    await save(page, 'doc-linked');
    await ctx.close();
  },
  async 'gear-document'() {
    const ctx = await context(DESK(1280));
    const page = await newPage(ctx, {width: 1280, height: 760});
    await page.goto(`${B}/studio/doc/${lessonId}`, {waitUntil: 'load'});
    await page.waitForSelector('[data-parseh-gear]', {state: 'attached', timeout: 15000});
    await page.evaluate(() => document.fonts.ready);
    await sleep(300);
    await gearOpen(page);
    await scrollGroup(page, 'text');
    await save(page, 'gear-document', {x: 640, y: 0, width: 640, height: 760});
    await ctx.close();
  },
  /* the grid of activities, and a follow-up half-way (dialect-exercises/follow-up.md) */
  async 'add-exercise'() {
    const ctx = await context(DESK(1280));
    const page = await newPage(ctx, {width: 1100, height: 1180});
    await page.goto(`${B}/studio/doc/${lessonId}/edit`, {waitUntil: 'load'});
    await page.waitForSelector('#sheet .exercise, #sheet h1', {timeout: 15000});
    await page.evaluate(() => document.fonts.ready);
    await page.locator('details.dropdown', {has: page.locator('#btn-exercise')}).locator('summary').click();
    await page.locator('#btn-exercise').click();
    await page.waitForSelector('.ex-picker .ex-type');
    await sleep(300);
    await save(page, 'add-exercise', page.locator('.ex-picker'));
    await ctx.close();
  },
  async 'follow-up'() {
    const ctx = await context(DESK(1280));
    const page = await newPage(ctx, {width: 900, height: 1300});
    await page.goto(`${B}/studio/doc/${followUpId}`, {waitUntil: 'load'});
    await page.waitForSelector('#sheet .ex-chain', {timeout: 15000});
    await page.evaluate(() => document.fonts.ready);
    await page.locator('.ex-step[data-step="1"] [data-correct="1"]').click();
    await page.locator('.ex-step[data-step="1"] .ex-step-check').click();
    await page.locator('.ex-step[data-step="1"] .ex-step-next').click();
    // an answer pressed on the reading view says "Copied: …"; the picture is of the chain, not of that
    await page.evaluate(() => { const t = document.querySelector('#toast'); if (t) t.hidden = true; });
    await sleep(500);
    await save(page, 'follow-up', page.locator('#sheet .ex-chain'));
    await ctx.close();
  },
  async editor() {
    const ctx = await context(DESK(1280));
    const page = await newPage(ctx, {width: 1280, height: 640});
    await page.goto(`${B}/studio/doc/${lessonId}/edit`, {waitUntil: 'load'});
    await page.waitForSelector('[data-parseh-gear]', {state: 'attached', timeout: 15000});
    await page.waitForSelector('#sheet .exercise, #sheet h1', {timeout: 15000});
    await page.evaluate(() => document.fonts.ready);
    await sleep(700);
    await save(page, 'editor');
    await ctx.close();
  },
  /* The studio's library (a0.6.2): the short bar -- + New, the three menus, Stop server apart -- and, under the filters, the
     row of the documents shown.  A few documents more, in other languages and with tags, are made for the picture and
     taken away after it, so that every other picture meets the library it always met. */
  async 'studio-library'() {
    const extra = [];
    for (const [title, lang, tags, body] of [
      ['سلام و احوال‌پرسی', 'fa', ['greetings', 'beginner'], '[سلام]{tl} = *hello*.'],
      ['あいさつ', 'ja', ['greetings', 'beginner'], '[こんにちは]{tl} = *hello*.'],
      ['Phrasal verbs', 'en', ['verbs'], '[to give up]{tl}, [to look after]{tl}.'],
      ['Il passato prossimo', 'it', ['grammar', 'verbs'], '[Ho mangiato una mela.]{tl}']])
      extra.push(await makeDoc(`---\ntitle: ${title}\ntarget: ${lang}\n---\n\n${body}\n`, tags));
    const ctx = await context(DESK(1280));
    try {
      const page = await newPage(ctx, {width: 1100, height: 760});
      await page.goto(`${B}/studio/`, {waitUntil: 'load'});
      await page.waitForSelector('#cards .card:not([hidden])', {timeout: 15000});
      await page.waitForSelector('#btn-open-file:not([hidden])', {state: 'attached', timeout: 15000});
      await page.waitForFunction(() => !/ 0 shown/.test(document.querySelector('#btn-download-shown').textContent));
      await page.evaluate(() => document.fonts.ready);
      await sleep(500);
      // down to the end of the second row of cards, and no further
      const foot = await page.evaluate(() => {
        const cards = [...document.querySelectorAll('#cards .card:not([hidden])')];
        const tops = [...new Set(cards.map(c => Math.round(c.getBoundingClientRect().top)))].sort((a, b) => a - b);
        const upTo = tops.length > 2 ? tops[2] : Infinity;
        return Math.ceil(Math.max(...cards.filter(c => c.getBoundingClientRect().top < upTo).map(c => c.getBoundingClientRect().bottom))) + 8;
      });
      await save(page, 'studio-library', {x: 0, y: 0, width: 1100, height: Math.min(foot, 760)});
      await page.locator('#menu-open > summary').click();
      await page.waitForSelector('#btn-open-file', {state: 'visible'});
      await sleep(200);
      const under = await page.evaluate(() => Math.ceil(document.querySelector('#menu-open .menu').getBoundingClientRect().bottom) + 14);
      await save(page, 'studio-library-menus', {x: 0, y: 0, width: 1100, height: under});
      await page.keyboard.press('Escape');
    } finally {
      await ctx.close();
      for (const id of extra) { const r = await fetch(`${B}/studio/api/docs/${id}`, {method: 'DELETE'}); await r.body?.cancel(); }
    }
  },
  /* "Open a file…": the browser on a person's own folder, the file's page with its bar, and the question a Markdown file raises */
  async 'open-file'() {
    const ctx = await context(DESK(1280));
    const page = await newPage(ctx, {width: 1100, height: 700});
    await page.goto(`${B}/studio/`, {waitUntil: 'load'});
    await page.waitForSelector('#btn-open-file:not([hidden])', {state: 'attached', timeout: 15000});
    await page.evaluate(() => document.fonts.ready);
    await page.locator('#menu-open > summary').click();      // the bar's "Open / import ▾" menu (a0.6.2)
    await page.locator('#btn-open-file').click();
    await page.waitForSelector('.of-modal .of-path');
    await page.fill('.of-path', MINE + '/');
    await page.press('.of-path', 'Enter');
    await page.waitForFunction(() => [...document.querySelectorAll('.of-list .of-n')].some(n => n.textContent === 'Greetings.md'));
    await page.locator('.of-row', {hasText: 'Verbs of motion.md'}).first().click();
    await sleep(400);
    await save(page, 'open-file', page.locator('.of-modal'));
    await ctx.close();
  },
  async 'open-file-bar'() {
    const ctx = await context(DESK(1280));
    const page = await newPage(ctx, {width: 1100, height: 330});
    await page.goto(`${B}/studio/`, {waitUntil: 'load'});
    await page.waitForSelector('#btn-open-file:not([hidden])', {state: 'attached', timeout: 15000});
    await page.locator('#menu-open > summary').click();      // the bar's "Open / import ▾" menu (a0.6.2)
    await page.locator('#btn-open-file').click();
    await page.waitForSelector('.of-modal .of-path');
    await page.fill('.of-path', MINE + '/Verbs of motion.md');
    await page.press('.of-path', 'Enter');
    await page.waitForURL(/\/open\/[0-9a-f]{12}\/doc\//, {timeout: 15000});
    await page.waitForSelector('#filebar .fb-name:not(:empty)');
    await page.fill('#tag-input', 'verbs');
    await page.press('#tag-input', 'Enter');
    await page.evaluate(() => window.dispatchEvent(new Event('focus')));
    await page.waitForFunction(() => /not saved/.test(document.querySelector('#filebar .fb-state').textContent), null, {timeout: 8000});
    await page.evaluate(() => document.fonts.ready);
    await sleep(500);
    await save(page, 'open-file-bar', {x: 0, y: 0, width: 1100, height: 190});
    await page.locator('#filebar .fb-close').click();
    await page.waitForSelector('.of-modal');
    await page.locator('.of-modal button', {hasText: 'Close without saving'}).click();
    await page.waitForURL(u => !/\/open\//.test(u.pathname));
    await ctx.close();
  },
  async 'open-file-format'() {
    const ctx = await context(DESK(1280));
    const page = await newPage(ctx, {width: 1100, height: 600});
    await page.goto(`${B}/studio/`, {waitUntil: 'load'});
    await page.waitForSelector('#btn-open-file:not([hidden])', {state: 'attached', timeout: 15000});
    await page.locator('#menu-open > summary').click();      // the bar's "Open / import ▾" menu (a0.6.2)
    await page.locator('#btn-open-file').click();
    await page.waitForSelector('.of-modal .of-path');
    await page.fill('.of-path', MINE + '/Greetings.md');
    await page.press('.of-path', 'Enter');
    await page.waitForURL(/\/open\/[0-9a-f]{12}\/doc\//, {timeout: 15000});
    await page.waitForSelector('#filebar .fb-name:not(:empty)');
    await page.fill('#tag-input', 'greetings');
    await page.press('#tag-input', 'Enter');
    await page.evaluate(() => window.dispatchEvent(new Event('focus')));
    await page.waitForFunction(() => /not saved/.test(document.querySelector('#filebar .fb-state').textContent), null, {timeout: 8000});
    await page.locator('#filebar .fb-save').click();
    await page.waitForSelector('.of-modal .of-zip');
    await sleep(400);
    await save(page, 'open-file-format', page.locator('.of-modal'));
    await page.locator('.of-modal button', {hasText: 'Cancel'}).click();
    await page.locator('#filebar .fb-close').click();
    await page.waitForSelector('.of-modal');
    await page.locator('.of-modal button', {hasText: 'Close without saving'}).click();
    await page.waitForURL(u => !/\/open\//.test(u.pathname));
    await ctx.close();
  },
  async 'own-tab'() {
    const ctx = await context(DESK(1280));
    const page = await newPage(ctx, {width: 1280, height: 640});
    await page.goto(`${B}/studio/doc/${lessonId}/edit`, {waitUntil: 'load'});
    await page.waitForSelector('#sheet .exercise, #sheet h1', {timeout: 15000});
    const opened = ctx.waitForEvent('page');
    await page.click('#pv-own-tab');
    const live = await opened;
    await live.waitForURL(/live=1/, {timeout: 15000});
    await live.setViewportSize({width: 1280, height: 640});
    await live.waitForFunction(() => /From the editor/.test(document.querySelector('#live-say').textContent), null, {timeout: 15000});
    await live.evaluate(() => document.fonts.ready);
    await sleep(700);
    await save(live, 'own-tab');
    await ctx.close();
  },
  async 'gear-deck'() {
    const ctx = await context(DESK(1280));
    const page = await newPage(ctx, {width: 1280, height: 760});
    await page.goto(`${B}/exercises/deck/${deckPath}/`, {waitUntil: 'load'});
    await page.waitForSelector('[data-parseh-gear]', {state: 'attached', timeout: 15000});
    await page.evaluate(() => document.fonts.ready);
    await sleep(300);
    await gearOpen(page);
    await scrollGroup(page, 'text');
    await save(page, 'gear-deck', {x: 640, y: 0, width: 640, height: 760});
    await ctx.close();
  },
  async 'study-gif'() {
    // studying a deck: the front of a card, its back with the four ratings, the pointer on Good, and the next card
    const dir = `${WORK}/study`;
    await Deno.mkdir(dir, {recursive: true});
    const ctx = await context(DESK(720));
    const page = await newPage(ctx, {width: 720, height: 560});
    await page.goto(`${B}/exercises/deck/${deckPath}/study`, {waitUntil: 'load'});
    await page.waitForSelector('#study-stage .ex-flashcard', {timeout: 15000});
    await page.evaluate(() => document.fonts.ready);
    await sleep(600);
    await page.screenshot({path: `${dir}/f0.png`});
    await page.getByRole('button', {name: 'Show answer'}).click();
    await sleep(700);
    await page.screenshot({path: `${dir}/f1.png`});
    const good = page.locator('button:has-text("Good")').first();
    await good.hover();
    await sleep(400);
    await page.screenshot({path: `${dir}/f2.png`});
    await good.click();
    await sleep(900);
    await page.screenshot({path: `${dir}/f3.png`});
    const file = `${OUT}/${FILES['study-gif']}`;
    await Deno.mkdir(file.replace(/\/[^/]*$/, ''), {recursive: true});
    await run(['magick', '-delay', '170', '-loop', '0', `${dir}/f0.png`, `${dir}/f1.png`, '-delay', '90', `${dir}/f2.png`,
               '-delay', '220', `${dir}/f3.png`, '-layers', 'Optimize', '-colors', '64', file]);
    saved.push(FILES['study-gif']);
    console.log('  saved', FILES['study-gif']);
    await ctx.close();
  },
  // REVIEW LATER in the reader (lib/later-reader.js).  A chunk is flagged the way a person does it with a keyboard:
  // the pointer on the chunk and the L key.
  async 'later-cloud'() {
    const ctx = await context(DESK(1000));
    const page = await openReader(ctx, 'fa', {width: 1000, height: 640});
    await gearOpen(page);
    await gearRow(page, 'hover').locator('button.pg-switch').click();
    await gearClose(page);
    await page.locator('main .p1 .w').nth(1).hover();
    await page.waitForSelector('#cloud .mklater', {state: 'visible', timeout: 8000});
    await sleep(500);
    const b = await box(page, '#cloud');
    await save(page, 'later-cloud', grow({x: b.x, y: b.y, width: b.width, height: b.height}, 16));
    await ctx.close();
  },
  async 'later-marks'() {
    const ctx = await context(DESK(860));
    const page = await openReader(ctx, 'fa', {width: 860, height: 700});
    await flagChunks(page, [0, 2]);
    await page.mouse.move(5, 5);
    await sleep(400);
    const b = await page.evaluate(() => { const a = document.querySelector('main .sub'); const r = a.getBoundingClientRect(); return {x: r.x, y: r.y, width: r.width, height: r.height}; });
    await save(page, 'later-marks', {x: Math.max(0, b.x - 20), y: Math.max(0, b.y - 10), width: Math.min(860, b.width + 40), height: Math.min(380, b.height + 20)});
    await ctx.close();
  },
  async 'later-panel'() {
    const ctx = await context(DESK(1000));
    const page = await openReader(ctx, 'fa', {width: 1000, height: 640});
    await flagChunks(page, [0, 2]);
    await hit(page, '.later-btn');
    await page.waitForSelector('.lp-panel', {state: 'visible', timeout: 8000});
    await sleep(900);
    await save(page, 'later-panel');
    await ctx.close();
  },
  async 'later-phone'() {
    const ctx = await context(PHONE, {parseh_mode: 'mobile'});
    const page = await openReader(ctx, 'fa');
    await flagChunks(page, [0, 2], 'key');
    await page.waitForSelector('.later-btn:not([hidden])', {timeout: 8000});
    await hit(page, '.later-btn');
    await page.waitForSelector('.lp-panel', {state: 'visible', timeout: 8000});
    await sleep(900);
    await save(page, 'later-phone');
    await ctx.close();
  },
  async 'later-player'() {
    const ctx = await context(DESK(1000));
    const page = await openPlayer(ctx, {width: 1000, height: 625});
    await page.click('#sbs');
    await sleep(400);
    for (const [i, j] of [[1, 2], [2, 1]]) {
      const w = page.locator(`.seg[data-i="${i}"] .fa .w`).nth(j);
      await w.scrollIntoViewIfNeeded();
      await w.hover();
      await sleep(500);
      await page.keyboard.press('l');
      await sleep(500);
      await page.mouse.move(2, 2);
      await sleep(400);
    }
    await sleep(4500);
    await hit(page, '.later-btn');
    await page.waitForSelector('.lp-panel', {state: 'visible', timeout: 8000});
    await sleep(900);
    await save(page, 'later-player');
    await ctx.close();
  },
  async 'reading-help'() {
    // a hub of its own over the same toolbox, whose dictionaries, sentences, models and kanji pack are the ones the page is about
    const WIKT = 'Wiktionary, extracted by kaikki.org (wiktextract)';
    const rows = {...DICTS, ja: [['猫', 'neko', 'noun', 'cat'], ['犬', 'inu', 'noun', 'dog']]};
    const shelf = {tag: '-rh', engine: true, translators: ['quickmt'],
      dict: {fa: {meta: {entries: '16942', source: WIKT, licence: 'CC BY-SA 4.0', built: '2026-09-02'}},
             ja: {older: true, meta: {entries: '43000', source: WIKT, licence: 'CC BY-SA 4.0', built: '2026-06-11'}}},
      corpus: [{code: 'fa', gloss: 'en', meta: {pairs: '8454', source: 'Tatoeba (tatoeba.org)', licence: 'CC BY 2.0 FR', built: '2026-09-02'}}],
      mt: [{code: 'fa', gloss: 'en', bytes: 22_000_000, meta: {source: 'Mozilla Firefox Translations models', licence: 'CC BY-SA 4.0', built: '2026-09-02'}}],
      packs: {kanjivg: {entries: 6700, built: '2026-08-03', source: 'KanjiVG', licence: 'CC BY-SA 3.0'}}};
    // ... over a copy of the toolbox whose shelf has Persian and Japanese on it and nothing else, so that the two cards come one under the other
    const COPY = WORK + '-rh';
    await run(['cp', '-a', WORK, COPY]);
    for (const lang of ['arabic', 'chinese', 'english', 'hindi', 'italian']) await Deno.remove(`${COPY}/root/books/${lang}`, {recursive: true});
    await Deno.remove(`${COPY}/root/youtube/videos/english`, {recursive: true}).catch(() => {});
    const {proc, port: free} = await hubOf(COPY, rows, shelf);
    try {
      const at = `http://127.0.0.1:${free}`;
      for (const t = Date.now();;) {
        try { const r = await fetch(at + '/'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
        if (Date.now() - t > 60000) throw Error('the second hub did not start');
        await sleep(250);
      }
      const ctx = await context(DESK(960));
      const page = await newPage(ctx, {width: 960, height: 1900});
      await page.goto(at + '/settings/reading-help/', {waitUntil: 'load'});
      await page.waitForSelector('.rh .card, .rh section', {timeout: 15000});
      await page.evaluate(() => document.fonts.ready);
      await sleep(1200);
      // down to the end of what Parseh glosses Persian with: measured, not a number
      const ends = sel => page.evaluate(s => { const r = document.querySelector(s).getBoundingClientRect(); return [Math.floor(r.top + scrollY), Math.ceil(r.bottom + scrollY)]; }, sel);
      await save(page, 'reading-help', {x: 0, y: 0, width: 960, height: (await ends('[data-gl-pair="fa-en"]'))[1] + 8});
      // and Persian's translators: the heading over them, and a row for each (a0.8.10)
      const top = (await ends('#lang-fa [data-together="fa-en"]'))[0], last = (await ends('#lang-fa [data-row="model:fa-en~nllb"]'))[1];
      await page.setViewportSize({width: 960, height: last + 40});
      await save(page, 'reading-help-translators', {x: 0, y: top - 2, width: 960, height: last - top + 8});
      await ctx.close();
    } finally { try { proc.kill('SIGTERM'); } catch (_) {} await proc.status.catch(() => {}); await Deno.remove(COPY, {recursive: true}).catch(() => {}); }
  },
  async library() {
    const ctx = await context(DESK(720));
    const page = await newPage(ctx, {width: 720, height: 1040});
    await page.goto(B + '/books/', {waitUntil: 'load'});
    await page.evaluate(() => document.fonts.ready);
    await sleep(600);
    await save(page, 'library');
    await ctx.close();
  },
  async decks() {
    const ctx = await context(DESK(960));
    const page = await newPage(ctx, {width: 960, height: 480});
    await page.goto(B + '/exercises/', {waitUntil: 'load'});
    await page.waitForSelector('.dk-card', {timeout: 15000});
    await page.evaluate(() => document.fonts.ready);
    await sleep(500);
    await page.locator('.dk-card').first().locator('summary').click();      // the ⋯ of the first deck
    await sleep(500);
    await page.mouse.move(2, 2);
    await save(page, 'decks');
    await ctx.close();
  },
  async hub() {
    const ctx = await context(DESK(1000));
    const page = await newPage(ctx, {width: 1000, height: 484});
    await page.goto(B + '/', {waitUntil: 'load'});
    await page.evaluate(() => document.fonts.ready);
    await sleep(500);
    await save(page, 'hub');
    await ctx.close();
  },
  async text() {
    // three Italian sentences made up here, their glosses as Parseh keeps them (the sentence store); one chunk it was not sure of
    const said = {
      'Stamattina la vicina ha lasciato le chiavi sul tavolo.': ['This morning the neighbour left the keys on the table.',
        [['Stamattina', 'this morning'], ['la vicina', 'the neighbour'], ['ha lasciato', 'she left'], ['le chiavi', 'the keys'], ['sul tavolo.', 'on the table']]],
      'Il gatto ci dorme sopra da un’ora.': ['The cat has been sleeping on them for an hour.',
        [['Il gatto', 'the cat'], ['ci dorme sopra', 'sleeps on them', 'refuse'], ['da un’ora.', 'for an hour']]],
      'Chi lo sveglia?': ['Who will wake him?', [['Chi', 'who'], ['lo sveglia?', 'wakes him']]]};
    const {text} = await (await post('/texts/api/new', {text: Object.keys(said).join(' '), code: 'it', gloss: 'en', title: 'The keys'})).json();
    await py(String.raw`
import json, sys
sys.path[:0] = ['lib', 'markdown/app', 'markdown/exlex', 'youtube/lib', '.']
import texts
texts.STORE = sys.argv[1] + '/texts'
for s, (whole, chunks) in json.loads(sys.argv[2]).items():
    texts.keep_sentence('it', 'en', s, {'by': 'parseh', 'made': {'levels': ['dictionary', 'translator']}, 'translation': {'text': whole, 'by': 'a translator'}, 'chunks': [
        dict({'fa': c[0], 'en': c[1], 'signs': {}}, **({'doubt': {'joint': 'whole', 'judge': {'outcome': c[2]}}} if len(c) > 2 else {})) for c in chunks]}, None)
`, WORK, JSON.stringify(said));
    const ctx = await context(DESK(900));
    const page = await newPage(ctx, {width: 900, height: 1100});
    await page.goto(`${B}/texts/${text.folder}/${text.id}/`, {waitUntil: 'load'});
    await page.waitForSelector('.tx-doubt', {timeout: 15000});
    await page.evaluate(() => document.fonts.ready);
    await hit(page, '.tx-doubt .tx-fa');
    await page.waitForSelector('.tx-sheet:not([hidden])');
    await page.mouse.move(2, 2);
    await sleep(500);
    await save(page, 'text', {x: 0, y: 0, width: 900, height: await page.evaluate(() => Math.ceil(document.querySelector('.tx-s:last-of-type').getBoundingClientRect().bottom + 24))});
    await ctx.close();
  },
  async 'hub-later'() {
    await seedFlags();
    const ctx = await context(DESK(1000));
    const page = await newPage(ctx, {width: 1000, height: 600});
    await page.goto(B + '/', {waitUntil: 'load'});
    await page.evaluate(() => document.fonts.ready);
    await sleep(600);
    const door = page.locator('a.door[href="/later/"]');
    await door.scrollIntoViewIfNeeded();
    await sleep(300);
    await save(page, 'hub-later', door);
    await ctx.close();
  },
  async 'hub-words'() {
    const ctx = await context(DESK(1000));
    const page = await newPage(ctx, {width: 1000, height: 600});
    await page.goto(B + '/', {waitUntil: 'load'});
    await page.evaluate(() => document.fonts.ready);
    await sleep(600);
    const door = page.locator('a.door[href="/words/"]');
    await door.scrollIntoViewIfNeeded();
    await sleep(300);
    await save(page, 'hub-words', door);
    await ctx.close();
  },
  async 'words-pair'() {
    const ctx = await context(DESK(900));
    const page = await newPage(ctx, {width: 900, height: 1500});
    await page.goto(B + '/words/it-en/', {waitUntil: 'load'});
    await page.waitForSelector('[data-levels] li', {timeout: 15000});
    // (What this deck needs has its own picture: folded here, so the levels are in this one)
    await page.evaluate(() => { const n = document.querySelector('[data-wd-needs]'); if (n) n.open = false; return document.fonts.ready; });
    await sleep(500);
    // the pair, the pack, Study and the counts, the levels: down to the foot of the Levels card
    const top = await page.locator('h1.idx').first().boundingBox();
    const lv = await page.locator('[data-levels]').boundingBox();
    // the level range's own row went in a0.8.5 (What to study in one sheet): the Levels card is the foot then
    const range = (await page.locator('.wd-range').count()) ? await page.locator('.wd-range').boundingBox() : lv;
    const col = await page.locator('#wd-root').boundingBox();
    await save(page, 'words-pair', {x: Math.max(0, col.x - 16), y: Math.max(0, top.y - 16), width: Math.min(900, col.width + 32),
                                    height: Math.max(lv.y + lv.height, range.y + range.height) - top.y + 32});
    await ctx.close();
  },
  async 'words-keep'() {
    const set = await (await post('/words/api/set-make', {code: 'it', gloss: 'en', name: 'Animals at home'})).json();
    for (const word of ['cane', 'gatto']) await (await post('/words/api/set-put', {code: 'it', gloss: 'en', id: set.id, word})).body?.cancel();
    const ctx = await context(DESK(900));
    const page = await newPage(ctx, {width: 900, height: 1000});
    await page.goto(B + '/words/it-en/', {waitUntil: 'load'});
    await page.waitForSelector('.wk-card .wk-parts', {timeout: 15000});
    await page.evaluate(() => document.fonts.ready);
    await sleep(500);
    await save(page, 'words-keep', page.locator('.wk-card'));
    await ctx.close();
  },
  async 'words-needs'() {
    const ctx = await context(DESK(900));
    const page = await newPage(ctx, {width: 900, height: 1400});
    await page.goto(B + '/words/it-en/', {waitUntil: 'load'});
    await page.waitForSelector('[data-wd-needs]', {timeout: 15000});
    await page.evaluate(() => { document.querySelector('[data-wd-needs]').open = true; return document.fonts.ready; });
    await sleep(600);
    await save(page, 'words-needs', page.locator('[data-wd-needs]'));
    await ctx.close();
  },
  async 'words-your-books'() {
    // an Italian book and a video beside the toolbox's own book, on the shelf for this picture alone: read into the deck by the door itself
    const PUT = `import sys; sys.path.insert(0, 'tests')
import words_shelf_fixture as SF
SF.book(sys.argv[1] + '/root/books')
SF.video(sys.argv[1] + '/root/youtube/videos', *SF.GOOD, SF.GOOD_CHUNKS)`;
    await run([PY, '-c', PUT, WORK]);
    await (await post('/words/api/shelf-read', {code: 'it', gloss: 'en', topic: 'book:cane-gatto'})).body?.cancel();
    const ctx = await context(DESK(900));
    try {
      const page = await newPage(ctx, {width: 900, height: 1200});
      await page.goto(B + '/words/it-en/', {waitUntil: 'load'});
      await page.waitForSelector('[data-wd-shelf]', {timeout: 15000});
      await page.click('[data-wd-shelf] summary');
      await page.waitForFunction(() => { const r = [...document.querySelectorAll('.wd-shelf-item')];
        return r.length >= 3 && !document.querySelector('[data-shelf-reading], [data-shelf-failed]'); }, null, {timeout: 60000});
      await page.evaluate(() => document.fonts.ready);
      await sleep(600);
      await save(page, 'words-your-books', page.locator('[data-wd-shelf]'));
    } finally {
      await ctx.close();
      for (const d of ['books/italian/cane-gatto', 'youtube/videos/italian/vgood']) await Deno.remove(`${WORK}/root/${d}`, {recursive: true});
    }
  },
  async 'hub-foot'() {
    const ctx = await context(DESK(1000));
    const page = await newPage(ctx, {width: 1000, height: 700});
    await page.goto(B + '/', {waitUntil: 'load'});
    await page.evaluate(() => document.fonts.ready);
    // the temporary toolbox listens on a free port; the picture says the address a person's own Parseh answers on
    await page.evaluate(() => { const a = document.querySelector('.foot .addr'); if (a) a.textContent = 'https://localhost:7654/';
      document.querySelectorAll('.foot code').forEach(c => { c.textContent = c.textContent.replace(/localhost:\d+/, 'localhost:7654'); }); });
    const foot = page.locator('.hub-browser .foot, .foot').first();
    await foot.scrollIntoViewIfNeeded();
    await sleep(400);
    await save(page, 'hub-foot', foot);
    await ctx.close();
  },
  async 'later-hub'() {
    await seedFlags();
    const ctx = await context(DESK(1000));
    const page = await newPage(ctx, {width: 1000, height: 640});
    await page.goto(B + '/later/', {waitUntil: 'load'});
    await page.waitForSelector('.lr', {timeout: 15000});
    await page.evaluate(() => document.fonts.ready);
    await sleep(700);
    await save(page, 'later-hub');
    await ctx.close();
  },
  async 'modes-gif'() {
    // a phone's hub: the browser interface, Mobile pressed, ◐ through dark and sepia, and back to Browser
    const dir = `${WORK}/modes`;
    await Deno.mkdir(dir, {recursive: true});
    const ctx = await context({viewport: {width: 390, height: 640}, isMobile: true, hasTouch: true, deviceScaleFactor: 1},
                              {parseh_mode: 'browser', parseh_theme: 'light'});
    const page = await newPage(ctx);
    await page.goto(B + '/', {waitUntil: 'load'});
    await page.evaluate(() => document.fonts.ready);
    await sleep(700);
    let n = 0;
    const frame = async () => { await sleep(700); await page.screenshot({path: `${dir}/f${n++}.png`}); };
    await frame();
    await hit(page, '[data-parseh-mode="mobile"]');
    await frame();
    await hit(page, '[data-parseh-theme]');
    await frame();
    await hit(page, '[data-parseh-theme]');
    await frame();
    await hit(page, '[data-parseh-mode="browser"]');
    await frame();
    const file = `${OUT}/${FILES['modes-gif']}`;
    await Deno.mkdir(file.replace(/\/[^/]*$/, ''), {recursive: true});
    await run(['magick', '-delay', '130', '-loop', '0', `${dir}/f0.png`, `${dir}/f1.png`, `${dir}/f2.png`, `${dir}/f3.png`,
               '-delay', '220', `${dir}/f4.png`, '-layers', 'Optimize', '-colors', '128', file]);
    saved.push(FILES['modes-gif']);
    console.log('  saved', FILES['modes-gif']);
    await ctx.close();
  },
  async 'working-hub'() {
    const upload = await uploading();
    try {
      const ctx = await context(DESK(800));
      const page = await newPage(ctx, {width: 800, height: 330});
      await page.goto(B + '/', {waitUntil: 'load'});
      await page.waitForSelector('#parseh-working:not([hidden]) .pa-open', {timeout: 15000});
      await page.evaluate(() => document.fonts.ready);
      await sleep(600);
      await save(page, 'working-hub');
      await ctx.close();
    } finally { await upload.end(); }
  },
  async 'mobile-hub-working'() {
    const upload = await uploading();
    try {
      const ctx = await context({viewport: {width: 390, height: 560}, isMobile: true, hasTouch: true, deviceScaleFactor: 1}, {parseh_mode: 'mobile'});
      const page = await newPage(ctx);
      await page.goto(B + '/', {waitUntil: 'load'});
      await page.waitForSelector('#parseh-working:not([hidden]) .pa-open', {timeout: 15000});
      await page.evaluate(() => document.fonts.ready);
      await sleep(600);
      await save(page, 'mobile-hub-working');
      await ctx.close();
    } finally { await upload.end(); }
  },
  async 'dictionary-sheet'() {
    // a phone, the dictionary switched on, a chunk tapped: over a book, and over a video under its pinned picture
    const dir = `${WORK}/sheets`;
    await Deno.mkdir(dir, {recursive: true});
    const ctx = await context(PHONE, {parseh_mode: 'mobile'});
    const book = await openReader(ctx, 'fa');
    await book.waitForSelector('#dictmode:not([hidden])', {state: 'attached', timeout: 15000});
    await gearOpen(book, 'looking');                 // the sheet draws one theme at a time: each row in its own
    await gearRow(book, 'dictmode').locator('button.pg-switch').tap();
    await gearOpen(book, 'levels');
    await gearRow(book, 'hover').locator('button.pg-switch').tap();
    await sleep(300);
    await gearClose(book);
    await book.locator('main .p1 .w').first().evaluate(e => e.scrollIntoView({block: 'center'}));
    await sleep(300);
    await book.locator('main .p1 .w').first().tap();
    await book.waitForFunction(() => !document.getElementById('cloud').hidden, null, {timeout: 8000});
    await hit(book, '#cloud .mkdict');
    await book.waitForSelector('.m-dsheet', {state: 'visible', timeout: 8000});
    await sleep(900);
    await book.screenshot({path: `${dir}/book.png`});
    const video = await openPlayer(ctx);
    await gearOpen(video, 'looking');
    await gearRow(video, 'dict').locator('button.pg-switch').tap();
    await sleep(300);
    await gearClose(video);
    await video.locator('.seg[data-i="1"] .fa .w').nth(2).tap();
    await video.waitForFunction(() => !document.getElementById('cloud').hidden, null, {timeout: 8000});
    await hit(video, '#cloud .mkdict');
    await video.waitForSelector('.m-dsheet', {state: 'visible', timeout: 8000});
    await sleep(1200);
    await video.screenshot({path: `${dir}/video.png`});
    const file = `${OUT}/${FILES['dictionary-sheet']}`;
    await Deno.mkdir(file.replace(/\/[^/]*$/, ''), {recursive: true});
    await run(['magick', `${dir}/book.png`, '-background', 'white', '-splice', '0x0', '(', '-size', '24x844', 'xc:white', ')',
               `${dir}/video.png`, '+append', file]);
    saved.push(FILES['dictionary-sheet']);
    console.log('  saved', FILES['dictionary-sheet']);
    await ctx.close();
  },
};

try {
  for (const name of Object.keys(PICS)) {
    if (!wanted(name)) continue;
    console.log('\n' + name);
    try { await resetPrefs(); await resetLater(); await PICS[name](); }
    catch (e) { failed.push(name); console.log('  FAILED:', e.message.split('\n')[0]); }
  }
} finally {
  await browser.close();
  try { hub.kill('SIGTERM'); } catch (_) {}
  await hub.status.catch(() => {});
  await Deno.remove(WORK, {recursive: true}).catch(() => {});
  await Deno.remove('/tmp/ana', {recursive: true}).catch(() => {});      // a person's own folder, made for the pictures of Open a file
  if (!KEEP) await Deno.remove(OUT, {recursive: true}).catch(() => {});
}
// a picture that was not taken, or a name of FILES that no picture saved, is a picture the guide cannot be made again with
const missing = ONLY.length ? [] : Object.values(FILES).filter(f => !saved.includes(f));
console.log(KEEP ? `\n${saved.length} pictures saved` : `\n${saved.length} pictures taken and not kept (GUIDE_SHOTS_WRITE=1 saves them into html-guide/markdown/)`);
if (failed.length || missing.length) {
  console.log(`guide shots FAILED: ${failed.length ? 'could not be taken: ' + failed.join(', ') : ''}${missing.length ? ' not saved by any picture: ' + missing.join(', ') : ''}`);
  Deno.exit(1);
}

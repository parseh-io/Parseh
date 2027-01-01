# The Dictionary door (a0.8.7)

The contract of the door **Dictionary**, beside Books, Videos, the Studio, Exercises, Words and Review later. It is
written before the code because the Android app is built against it. The code is `lib/dictdoor.py` (routes and
answers), `lib/dictdoor.js` and `lib/dictdoor.css` (the pages).

## What the door is

The dictionaries written IN the language being read, opened and searched: a language's words explained in that
language (`lib/owndict.py`, `dict/<code>.own.<key>.db`, the sources `lib/languages.json` declares under `own_dicts`).
Not the bilingual dictionaries, with one exception: English's own dictionary is the bilingual `dict/en.db`, the
English Wiktionary's English entries, which `owndict` reads as English's source `bilingual`.

An entry is shown as the dictionary has it. Three controls, each its own button, add to it:

- **Translate.** Each definition and example written in the word's language translated by the translators installed
  for the pair, under the original, marked as a machine's translation with the translator's credit.
  Pressed before the page knows where it can run (the choice "Translations run on" is asked of the server as the page
  opens), it waits for that answer, so a remembered computer is used and nothing is translated elsewhere unasked.
- **Gloss with Parseh.** The same definitions and examples glossed by Parseh's own engine (`lib/glossing.py`), drawn as the
  reader draws a glossed line. Nothing is glossed before the press. A gloss, once made, is kept and reused.
- **Have an AI assistant review the glosses…** On the entry's page, once any of it is glossed (below, "The review by
  an AI assistant").

**Only what is written in the language looked up** (the owner, 2026-12-30). A bilingual dictionary and the written
entries explain a Persian word in English: those definitions are shown as they are, and are never counted, translated,
glossed, sent to another computer or put in a review's folder, whatever the reader's language. Where nothing shown is
in the word's language there is no button, and a note says so. A translation or a gloss of such a definition kept by an
earlier Parseh is still shown, without **Gloss again**, and stays in the store.

The result page draws each entry it lists as a card: its own dictionaries', the bilingual section's and a kept online
entry's (Dehkhoda's) alike. A card carries **Translate** and **Gloss with Parseh**, which act in place on the senses
the card shows (the entry's first, with its examples). Where the entry has more, a plain link says so: "All 56
senses". One drawing serves the entry's page and the card (`EntryView` in `lib/dictdoor.js`). Both go through the
same routes and stores, so what is done on one is shown on the other: the first twelve cards draw what is kept for
them as the page opens. Where nothing can do the work, the button stays and its press says why, with the way to
Settings → Reading help.

## The languages

Every language of the registry has at least one declared source (English through its bilingual dictionary). Sizes
measured on the dict lane's builds of 2026-12-22 (rules 2):

| Language | Source | Download | On disk | Entries |
|---|---|---|---|---|
| Persian | Persian Wiktionary | 19 MB | 31 MB | 83,223 |
| Arabic | Arabic Wiktionary | 23 MB | 36 MB | 18,375 |
| Arabic | Wikidata's Arabic lexemes | 500 MB | 28 MB | 10,157 |
| Italian | Italian Wiktionary | 44 MB | 82 MB | 68,486 |
| Japanese | Japanese Wiktionary | 67 MB | 85 MB | 123,900 |
| French | French Wiktionary | 755 MB | 466 MB | 553,043 |
| German | German Wiktionary | 314 MB | 268 MB | 193,232 |
| Turkish | Turkish Wiktionary | 49 MB | 61 MB | 193,879 |
| Turkish | KeNet, the Turkish WordNet | 54 MB | 41 MB | 110,013 |
| English | English Wiktionary (the dictionary itself) | as the dictionary | ~420 MB | 811,290 |
| Hindi | Hindi Wiktionary | 58 MB | 85 MB | 188,320 |
| Spanish | Spanish Wiktionary | 104 MB | 99 MB | 148,517 |
| Chinese | Chinese Wiktionary | 230 MB | 46 MB | 78,633 |
| Catalan | Catalan Wiktionary | 52 MB | 40 MB | 44,974 |

A variety (Arabic's `ar-eg`, ...) reads its base language's dictionaries. A language with nothing installed shows
its declared sources, each with its size and licence, and **Get a dictionary in <language>…**, which opens that
language's card in Settings → Reading help (`#lang-<code>`). The door's first page also names each language's online
dictionaries beside the installed ones, "asked only when you press its button" (`langs`: `online`, empty where the
switch is off). A language with an online dictionary has its search box even with nothing installed. A dictionary
built by an older Parseh says so with a link to its Update.

## Finding a word

`GET /dictionary/api/search?lang=<code>&q=<text>` searches in this order and gives each hit once:

1. **The word itself**: its headword as written or folded (`owndict.fold`), through a redirect, through the form
   table (an inflected form leads to its lemma): `owndict.entries(code, q)`, the senses in the page's order. `via` says which:
   `""`, `"redirect"`, `"form"` (with `of`, the lemma, and `tags`, the form's).
2. **Where 1 found nothing, the word's lemmas by the means this computer or device has**, tried in this order, each
   only if it is installed, and each looked up as in 1 (`via: "lemma"`, with `how`, the means and the change it made):
   - the **analyzer** of the language (`analyzer.analyze`), where one is installed;
   - the **bilingual dictionary**'s lemmas (`lookup.look_up`, no model), where that dictionary is installed. Persian
     می‌روم reaches رفتن this way, since the Persian Wiktionary lists few forms;
   - the language's **own endings** (`lib/lang/<code>.lookup.json`, the affix rules of `lookup._routes`), which need
     no other file: the means of a device that holds only the own-language dictionary. The shallowest change that
     finds an entry wins (Japanese 食べた → 食べる, Persian کتاب‌ها → کتاب). Hindi has no such rules.

   **Several lemmas for one written word: the commoner first** (`resolve.commoner_first`, on each dictionary's
   section; nothing added or removed). The order moves only on evidence installed here: the analyzer and the
   bilingual dictionary, each reading the word alone, name the same lemma first (never past the word itself where the
   frequency list shows that lemma more than three times rarer: *garten* keeps Garten before garen); or, between
   headwords that differ only in vowel marks, the marks contradict the sound of the bilingual dictionary's first
   entry (رفتن, raftan, "to go", before رُفتن, "to sweep"). With neither, the order is the dictionary's. This is the
   page's order alone: `owndict.entries` and `resolve.find`, which the glossing engine reads, are as they were.
3. **The longer entries the word belongs to**: idioms, compound verbs, proverbs (`owndict.units`).
4. **Headwords that begin with the text**, as suggestions (at most 20).

Where nothing is found the answer says why, so the page never says only "nothing found":

- `nowhere`: the form rows whose lemma has no entry in this file (`{"of": "andare", "tags": "..."}`): "andavo is a
  form of andare, which this dictionary has no entry for";
- `missing`: the means not installed that would have been tried, each `{"what": "analyzer" | "bilingual" | "endings"
  | "dictionary", "words": "..."}`, and the page links each to the Settings page that installs it. A language
  whose lookup rules declare no endings (`"affixes": []` in `lib/lang/<code>.lookup.json`, as Chinese's) is told of
  no inflected forms and has no "endings" line.

3. **The longer entries the word belongs to**: idioms, compound verbs, proverbs (`owndict.units`).
4. **Headwords that begin with the text**, as suggestions (at most 20).

The answer:

```json
{"ok": true, "lang": "fa", "q": "دست",
 "entries": [{"id": "fa.wiktionary:1234", "headword": "دست", "pos": "noun", "kind": "word", "via": "",
              "source": "fa.wiktionary", "first": "the first definition, plain text", "senses": 7}],
 "units": [{"id": "...", "headword": "دست از پا درازتر", "kind": "idiom", "source": "fa.wiktionary"}],
 "starting": [{"id": "...", "headword": "دستان", "kind": "word", "source": "fa.wiktionary"}],
 "sources": [{"id": "fa.wiktionary", "name": "Persian Wiktionary", "licence": "CC BY-SA 4.0", "url": "...",
              "installed": true, "entries": 83223, "download": 18849844, "size": 32530432}],
 "nowhere": [], "missing": []}
```

## Every dictionary in its own right

The owner, 2026-12-25: *"and that holds also for the other languages and other multiple sources of dictionaries
within the software itself"* — every source is another dictionary, never a fallback.

- **A search** shows the word in each dictionary that has it, each in a block of its own under its name and credit,
  in the registry's order (`lib/languages.json`). None is hidden and none merged: two dictionaries' entries of one
  headword are both listed.
- **Each dictionary is searched for itself.** One with no exact hit is still read by form, through another
  dictionary's own "form of" row, the analyzer, the bilingual look-up and the endings, even when another dictionary
  has the word as written. Its longer entries and its headwords that begin with the word are its own, each row
  naming its dictionary. (These ways are temporary: the dict lane's one resolver, "a written form → the entries it
  may belong to", replaces them once it is named.)
- **An entry's page** names the same word in every other dictionary that has it, and its own other pages, in a
  block each. An entry opens on its own page, so its **Translate** and **Gloss with Parseh** are its own, kept per
  entry and so per dictionary.
- **Every longer entry can be reached.** The first twelve are shown, then **Show all 113**, on a search and on an
  entry's page alike; a headword is listed once among the words that begin with the text.
- **Every block folds.** With one dictionary there is one block. With more, a line at the top names them all and
  what each found, as links to the blocks. With four, there are four blocks in the registry's order, each open where
  it found something, each folded with a tap, and a block that found nothing says so in one line.
- The answer: `search` gives `groups: [{"source", "name", "licence", "url", "entries", "units", "starting",
  "tried"}]`, and `entries`, `units`, `starting` are the groups' rows one after another. `entry` gives
  `elsewhere: [{"source", "name", "licence", "entries"}]`.
- Driven on Turkish *ev* and *evler*, in Wiktionary and KeNet.

### The bilingual dictionary, a dictionary of its own

The owner, 2026-12-26, asked whether the door should show the bilingual dictionary's entry where the own-language
dictionary has no definition: *"Yes, show it"*. The language's bilingual dictionary (`dict/<code>.db`, the one
Reading help's **Dictionary** row fetches) is one of its dictionaries at the door, for every language that has one
installed, a variety's too. It has the id `<code>.bilingual` and the name *English Wiktionary: Persian*, with its
credit and licence (`getdict.SOURCE`, CC BY-SA 4.0). The door asks owndict for it by one keyword (`bilingual`, in `dictdoor.DOOR_SOURCES`),
which is the door's alone: glossing, the packs and the units read the own-language dictionaries only, as before.

- **The word in both**: the own-language sections first, then the bilingual one, each in its own right.
- **Only in the bilingual one** (Persian شدن, ساختن; Italian casa, lungo, pages the own extract drops): its section
  is what answers. Nothing is "not found".
- **A form whose lemma only the bilingual dictionary has** (آوردم): found through that dictionary's own form rows,
  by the same resolver, and shown as "a form of آوردن".
- **Another `to` language than its own**: the senses are given as the dictionary writes them, in English, under
  the name that says so. **Translate** and **Gloss with Parseh** on its entry page work as on any entry.
- **A device in app mode** shows the dictionaries it holds, the bilingual one included where it holds it. It asks
  no paired computer for a search, as for every other dictionary.
- **A language still on the established lookup** (`new_lookup` off): its section stands beside the temporary
  way "the dictionary's look-up reads it as …". That way finds the OWN dictionary's entry of the lemma the
  bilingual look-up gives (رفتم → the own entry رفتن), which the bilingual section does not replace. The bilingual
  section shows the bilingual dictionary's own entry.

### The written database, a dictionary of its own

The owner, 2026-12-26: the written database's entries are *"additional dictionary entries"*. Where the language has a
shipped file (`data/written/<code>-<gloss>.written.tsv`: into English for Arabic, Persian, Hindi, Japanese, Turkish today), the door shows
it as one more source, `<code>.written-<gloss>`, read through owndict's `written=True` (`lib/writtensource.py`), the
door's second keyword in `dictdoor.DOOR_SOURCES`. The glossing engine never asks for it.

- **Its section** comes after the bilingual one and before the online dictionaries, under the record's name
  *Written entries (AI model)*, with its credit (`data/written/source.json`'s `by`) whole: it says an AI model wrote
  the entries and a second checked them, and that it is not a published dictionary.
- **A language with no file** shows nothing of it: no section, no name, no line.
- **Its entries open on their own page** (`<code>.written:<row>`), with Translate, Gloss with Parseh and the review,
  as every entry's.
- **Explained in English**: `explained_in` believes the entry, then its source's record (`"en"`), so the meanings
  are drawn left to right and, like the bilingual dictionary's definitions, are neither translated nor glossed: only the example
  is (above, *Only what is written in the language looked up*).
- **Its example** is a collection's sentence with a person's translation. The page says *(a person's translation,
  CoVoST 2)* where a dictionary's own example says *(the dictionary's)* (`trans_by`).

## A word with its sentence

The owner, 2026-12-26, on a link from a word in a text to the door that carries its sentence: *"I like this, do it
now"*. The link is the pages lane's (the reader, the player, the Words door); the door's side is this.

**The address** is `/dictionary/<code>/?q=<the word as written>&s=<its sentence>&at=<offset>`, and the search route
`/dictionary/api/search` takes the same `s` and `at`. `s` is plain text of at most 600 code points
(`dictdoor.SENTENCE_MAX`), trimmed around the word. `at` is the offset of the word's first character in `s`, in
Unicode code points. A word of an Arabic variety is opened at `/dictionary/ar/`: the path is the language, and the
variety's own bilingual dictionary is a section of that page where it is installed.

**A compound the page already resolved** (the reader's and the player's panel: هیچ جایِ → هیچ‌جا, تماس گرفتم →
تماس گرفتن, rufe … an → anrufen) is opened with `pieces=<at>:<len>,<at>:<len>…` in place of `at`. Offsets and
lengths are in code points of `s` as sent; there are 1 to 8 pieces, in order, not overlapping, each inside `s`
(`dictdoor.given_pieces`). Then the door takes `q`, the headword as the dictionary heads it, AS GIVEN. It looks
`q` up as a word typed alone, does not look for `q` in `s`, does not ask the analyzer, and claims no "reading in
your sentence". It shows the sentence with the pieces marked, and **Without the sentence** as before. `at` is
ignored, and a malformed list drops the sentence silently. `pieces` is kept on the door's links like `s`.

**The door checks the sentence** (`dictdoor.sentence`). `s` must hold `q` at `at`. If it does not, the door takes
the first place `q` stands in `s`, else the first place it stands whatever its case ("Yüz kişi geldi." holds yüz). If `q` is nowhere in `s`, the door drops the sentence without a word, answers as
typed alone, and takes `s` and `at` off the address. A longer sentence is trimmed to 600 code points around the word.

**It reads the word in its sentence** with what the computer has (`dictdoor.read_in`): the language's analyzer
(`analyzer.analyze`) on the whole sentence. The first token whose span meets the word's is taken, as the reader's
panel takes it (`glossunits._attach`). Its selection gives the lemma, else its first word's, and its first word
gives the part of speech. The token goes to the search's own call, `owndict.entries(code, q, token=…)`, so that
under the new lookup the resolver reads the word as the sentence does (`resolve.in_sentence`). The door writes no
look-up logic of its own. The part of speech is matched to the dictionaries' by `glossing.UPOS`, the table the
reader's panel uses.

**With that reading it orders and marks, and removes nothing** (`dictdoor._by_the_sentence`):

- In each dictionary's section, the entries whose headword is the sentence's lemma and whose part of speech is the
  sentence's come first. Each bears the mark *the reading in your sentence* (`in_sentence`). Every other entry stays
  below, in its order. *tu parti* puts partire first, *le parti* puts parte first.
- **A lemma the word alone did not reach** is asked of every dictionary as written (`owndict.entries`, the same call
  the search makes). It is shown first, marked, with the line *the analyzer reads it in your sentence as …*. Under the new lookup
  the resolver has usually reached it already through the token. The second ask is then not made.
- **An answering section still comes first**, as without a sentence. The online dictionaries' section stays last.
- **The reading is the analyzer's, and said so**: "The analyzer reads it in your sentence as …". An analyzer can be
  wrong: UDPipe reads *Domani tu parti per Roma.* as parte, a verb. Where no entry has the reading (`sentence`'s
  `marked`: 0), the line says "no entry here has that reading, so the entries stand as for the word alone", and
  nothing moves.
- **Readings and no choice**: a morphological analyzer without a tagger (Starlang's Turkish) gives the token's
  candidates and selects none. The sentence is then not used, and the line names the readings: "the analyzer gives
  readings of this word here, yüz (an adjective, a noun, a number), yüzmek (a verb), and chooses none".

**No analyzer installed, or a language without one, or a device that holds none:** the sentence is shown, the answer
is the typed-alone one, and the page says in one quiet line that the sentence was not used and why. On a computer
the line links to **Linguistic analysis…**, where the analyzer is fetched.

**On a device a paired computer reads it** (the owner, 2026-12-27): where `read_here` finds no analyzer, `read_in`
asks `syncjobs.read_word`, one call of the op `jobs.read` (8 s) to the first paired computer that accepts jobs and
lists the language in its capability `reads`. The answer is the same reading and token, so the order is the one that
computer would give; `sentence.by` names it and the line says "The analyzer on <computer> reads it …". The last 64
answers are kept in memory; the computer keeps nothing. With none that can, the line says why (`why_nobody`) and
what to do. An install that is not the app and has its send switch on asks too, and keeps its own line where nobody
reads the word.

**The page** (`lib/dictdoor.js` `sentenceBlock`) shows the sentence under the search box, with the word marked, in
the language's direction. Under it are what the sentence read the word as, or why it was not used, and a control of
its own, **Without the sentence**. That control opens the same word without `s` and `at`, read as typed alone.
Typing a new word in the box drops the sentence too, since the box sends `q` only. An entry page reached from such
a search carries `back` (this door's own search address, nothing else), and its first line leads **Back to … in
your sentence**.

**The sentence goes to the person's own paired computer at most, and never to an outside service.** The online dictionaries' sections (Dehkhoda and the others)
are opened and asked with the word alone, as before. `tests/smart/page/dictionary-door.mjs` proves that no outward link the
page offers holds a word of the sentence, and that no request leaves the computer. `tests/smart/fn/dictionary-sentence.py`
covers the rest on the fixtures with the harness's stand-in analyzer (`dictdoor_harness.StandIn`).

## Online dictionaries

The owner, 2026-12-25, verbatim: *"I have decided also how to fix the dehkhoda usage within dictdoor; instead of
installing the dictionary (the dictdoor will use the wikitionary entries for persian mainly) for the lacking words
that are instead present in the dehkhoda dictionary, it just connects to https://dehkhoda.ut.ac.ir/en/dictionary
for that specific research and downloads the content for that specific word and uses it for it's translation and
glossing, that is a fair use of their platform, of course that means it only works when connected online. This idea
can be reused for the other languages if there is a similar situation with a very good official dictionary that we
cannot download but that we can search online (some of them will even have APIs) this only concerns the
dictdoor"* — and then: *"no actually give the option also when the wikitionary entry is present and the same
always, this is not a fallback, is another supported dictionary"*.

**The owner's choice of sources, 2026-12-25 ("The recommended set")**, beside Dehkhoda: Turkish, the Güncel Türkçe
Sözlük of the Türk Dil Kurumu (sozluk.gov.tr, its `gts?ara=<word>` JSON); French, the Trésor de la langue française
informatisé (cnrtl.fr/definition/<word>); Catalan, the DCVB (dcvb.iec.cat/results.asp?word=<word>); Arabic, the
Doha Historical Dictionary (dohadictionary.org/dictionary/<word>: the vowelled spelling opens the entry, an
unvowelled word gives a list of matches, shown under the dictionary's name for the person to press one). No other
online dictionary is used. Chinese's Ministry dictionary is a download: an installed dictionary of the dict lane.

**Dehkhoda is read in the person's own browser** (the owner, 2026-12-25: *"just make a thing that opens the browser
page, the user clicks the CAPTCHA, and then the software captures the text automatically once the captcha is
passed"*). Its site answers a program with a browser check (ArvanCloud), so Parseh's server, scripts and tests never
ask it. The person's own browser opens the word's page; the person passes the check there if one appears (in the
owner's Firefox none did); the Parseh link extension (Firefox) or the app reads that one page and hands its entry to
the door. The section "Dehkhoda: the seam" below is the contract between the door, the extension and the app.

- **Data, not code.** `lib/onlinedicts.json` holds a row per dictionary: key, language, the name shown, who made it,
  the credit, how to ask (`kind`), the address asked, the link to the word's page, and what the reader looks for.
  `lib/onlinedict.py` has one reader per kind of answer: `json` (TDK), `page` (the entry in the page, or in a JSON
  state inside it: TLFi, DCVB), `list` (an entry, or a list of matching entries each with its own address: Doha).
- **Another dictionary, never a fallback.** A search shows a block for each online dictionary of the language beside
  the installed ones, always, whether or not they have the word: "Look up <word> in <name>". The search's top line
  names them with the others. An entry's page shows the same blocks for its headword (its vowel marks taken off), under
  the entry and outside it, so a translation that draws the entry again leaves them alone.
- **Asked only on the press**: one request for that word. Nothing is asked before a press, by a search, an entry
  page, a translation or a gloss, and never in a loop, for a list, from the engine, the Words door or a build. A
  list's match is asked only when it is pressed.
- **Its answer is an entry of its own**, `online.<key>:<word>`, with its source, the credit, the link to the word's
  page and the day it was asked, and its own **Translate** and **Gloss with Parseh**. When an installed dictionary
  has the word too, both are shown, each in its own right.
- **Kept on this install only** (`<root>/dictionary/online/`): a word fetched before is shown from there with
  **Fetch again**. In no pack, export, copy or sync.
- **A word the site does not have** is said so ("<name> has no entry for <word>") and remembered for a day.
- **An answer it cannot read fails closed**: "Parseh could not read the answer", with the link to the page. Nothing
  is guessed, and nothing that failed is kept.
- **Offline** the block stays; a press says at once, in words, that the dictionary is online and cannot be reached
  now (a deadline of `WAIT`, 12 s). It never spins.
- **One switch**, "Look words up in online dictionaries", on by default (`config/online-dictionaries.json`; shown on
  the door's home, and offered to the pages lane for Settings). Off, no block is shown and nothing leaves the install.
- **On a device** the device asks the site itself (its own serve.py): no job is sent.
- The routes: `GET /dictionary/api/online?lang=&q=` → `{"on", "rows": [{key, name, by, credit, kind, kept}]}`;
  `POST /dictionary/api/ask {"lang", "key", "word", "path"?, "again"?}` → the answer (`state` entry | list | absent |
  unreadable | offline | off); `POST /dictionary/api/online-switch {"on"}`.

### A sense's opening run

The coordinator, 2026-12-26, accepting the finding on Dehkhoda's ساختن: a sense there is a run of synonyms followed by
poets' citations, and the whole sense translated as one text comes out muddled, while its run glosses clearly. A row
of `lib/onlinedicts.json` may declare its senses' shape as data, `senses_open` (`sep`, `short_most`,
`citation_least`); nothing in the code names a dictionary. `onlinedict.opening_run` cuts each sense's items at `sep`;
the run is the leading items of at most `short_most` words, cut off only where an item of at least
`citation_least` words follows. A sense with no such run stays whole. Dehkhoda's row: `.`, 4, 8 (measured on its 56
senses of ساختن: every run is of items of 1 to 4 words, every citation of 8 or more).

- **The entry** (`as_entry`): each sense's `definition` is its run, its `citations` the rest, shown under it.
- **Translate and Gloss with Parseh** act on the runs (`_work` leaves a text with `cite` out). **The citations too
  (N senses)** on the entry page adds them on request (`cites`); the result card never takes them. Verse glosses
  poorly: the gloss's own line says how it was made, and nothing more is claimed.

## Dehkhoda: the seam

Fixed 2026-12-25 for the three lanes that build it: the door (this file, `lib/onlinedict.py`, `lib/dictdoor.js`),
the extension (`extensions/parseh-link`, its README, docs/network.md) and the app (the Android repository). The site
row says how it is read (`"kind": "capture"`): the mechanism is general, a row of that kind is read only through a
person's browser, and only Dehkhoda has one.

**The row** in `lib/onlinedicts.json`: key `dehkhoda`, language `fa`, name «لغت‌نامهٔ دهخدا», by the Dehkhoda Lexicon
Institute (University of Tehran), kind `capture`, the word's page
`https://dehkhoda.ut.ac.ir/en/dictionary/<the word, percent-encoded UTF-8>` (the word as the last path piece: no id,
no query; the owner's address bar, 2026-12-25). `onlinedict.ask` refuses a `capture` row: the server never asks it.

**Which way the door takes**, in this order, when the block is drawn:

1. **The app** (`window.ParsehApp.onlineDictionary` exists): the button "Look up <word> in Dehkhoda" calls
   `ParsehApp.onlineDictionary.lookUp("dehkhoda", word)`, which returns a promise of the capture below, or
   `{"state": "closed"}` (the person closed the view) or `{"state": "unreadable"}`. The page never passes an address.
   In a sheet of the app the door reaches that object through `ParsehBridge.app()`, whose script may arrive after the
   block is drawn: on its `parseh:bridge` event a row that would now be drawn otherwise is drawn again.
2. **The extension**: the page sends `{to: 'parseh-link', kind: 'ask'}` as the video door does; a `hello` whose
   `dict` is `{v: 1, sites: [...'dehkhoda'...], access: true}` means it can read Dehkhoda. The press sends, in the
   click handler itself (the extension refuses a lookup without the page's user activation),
   `{to: 'parseh-link', kind: 'lookup', site: 'dehkhoda', word, id}`; `id` is the door's token (at most 64
   characters of `[A-Za-z0-9_.:-]`), `word` 1–64 characters with no control character. The extension builds the
   address itself and opens it in a new tab linked to the Parseh tab. Its answers carry the `id`:
   - `dict-opened {id, url}` → the block says "Dehkhoda is open in another tab: its entry is read into Parseh as
     soon as it is there. The site may ask you to confirm you are a person; do that in the tab."
   - `dict-waiting {id, why: 'check'}` → the same line, with "Finish the check in the Dehkhoda tab."
   - `dict-result {id, at, capture}` → the door posts `capture` (below) to its route.
   - `dict-lost {id, why}`: `closed` → "The Dehkhoda tab was closed before its entry was read." and the button
     again; `reset` (the extension restarted) → the same, said so; `replaced` → nothing (a newer press wins, the
     earlier tab is never read).
   - `dict-refused {id, why}` (`press`, `site`, `word`, `access`, `open`) → for `open` "Firefox would not open the
     Dehkhoda tab." and the button again; otherwise the line of point 3, or for `access` "Firefox
     does not let the Parseh link extension read Dehkhoda: allow it on Firefox's Add-ons page (about:addons) →
     Parseh link → Permissions." That is true whether the site was never granted (an update from 0.8.3) or was
     taken away.
   A `hello` with no `dict`, or one without `dehkhoda`, is an extension too old: the update is offered as on the
   video page (`lib/linkext.py`'s `offer()`, carried to the page as the door's `link_xpi`).
3. **Neither** (another browser, a device's browser, no extension, the access taken away): the control is a link
   that opens the word's page on the site in a new tab (`target="_blank" rel="noopener noreferrer"`), with one line.
   The line says what the reading needs. Its guide link leads to
   `/guide/site/videos/firefox-link.html#dehkhoda-pages-for-the-dictionary-door`, and `tests/test_guide_addresses.py`
   holds every guide address the code writes to a page and its heading. Where NO extension answered:
   - **Firefox on this computer, with the signed file in this Parseh** (`link_xpi`; the player's test,
     `youtube/lib/ytlink.js` `offer()`): **Install the Parseh link extension (<version>)**, "then reload this page",
     and "how it works".
   - **Another browser:** the extension is for Firefox on this computer, with "how it works" and no install.
   Nothing else: the door does not ask the site.

**The capture** (one shape from the extension and the app, so the door has one reader):

    {"state": "entry" | "absent" | "unreadable",
     "source": "dehkhoda",
     "word": "<the word asked>",
     "url": "https://dehkhoda.ut.ac.ir/en/dictionary/<the word percent-encoded>",
     "content": null | {
       "summary": {"shown": n, "total": n} | null,
       "blocks": [{"key": "<the block's data-key, or \"\">",
                   "dictionary": "<.glossary-text>", "headword": "<.word>", "pron": "<.pronunciation>",
                   "source": "<.source>", "pos": "<.grammatical-identity>",
                   "body": "<.definitions .full-text, else .definitions .short-text: whitespace collapsed,
                            UNSPLIT, the site's || kept as they stand>"}]}}

- Every field is the element's text, whitespace collapsed: no markup, no links, nothing outside `.words-container`;
  a missing field is `""`. At most 100 blocks; the whole capture under 200,000 characters.
- `absent` is the page whose container holds `.list-view .empty` ("No results found."), with `content` null.
  Anything else (the browser check, a page still loading, an error page) is not an answer: the capturer waits.
- Only the page the person opened is read: never a link followed, never a second page, so `summary.total` above
  `summary.shown` is said on the entry as "more on the site's page".
- The extension's own fields beside it (`text`, split `senses`) are not needed; the door ignores them.
- **Too long** (the coordinator's one behaviour, 2026-12-25): the capturer keeps whole blocks only, in order, while
  the capture stays under 200,000 characters (and the first 100 blocks at most), and says what it left out in
  `truncated: {"kept": n, "of": m}` at the top level, present only then (`kept` equal to the blocks handed over, `of`
  greater). The entry then says "Parseh read the first n of m entries; open the page for the rest", with the link.
  Where even the first block does not fit, the capture is `{"state": "unreadable", "source", "word", "url",
  "content": null}`: the door says the entry is too long to read here, with the link, and keeps nothing.
- The size is counted as `len(json.dumps(capture, ensure_ascii=False))` (characters, as the extension's
  `JSON.stringify(capture).length`); a capture too long reaches the door already shortened by the capturer (the last
  blocks left out and `truncated` set, as above).

**The route**: `POST /dictionary/api/captured {"lang": "fa", "key": "dehkhoda", "capture": {...}}` → the same answer
as `/dictionary/api/ask` (`state` entry | absent | unreadable, `entries`, `ids`, the credit, the link, the day). The
server checks before it keeps anything: a `capture` row of that language; `capture.source` equal to the key;
`capture.word` the word of the block; `capture.url` on `dehkhoda.ut.ac.ir`, path `/en/dictionary/<word>` whose last
piece decodes to that word; the sizes above; every field a string. A capture that fails a check is "unreadable" and
nothing is kept. A posted capture is never fetched again by the server; it is the page the person saw.

**The reader** (`onlinedict.read_capture`) turns a capture into entries: one entry per block of the Dehkhoda
dictionary itself (`dictionary` «لغت‌نامهٔ دهخدا», either spelling of its ة/ۀ); blocks of the site's other
dictionaries are not read, and the entry says how many there were, with the link. The body's senses are split at
`||`; the first sense loses the leading `[ pron ]` and `(pos)` the site repeats from the block's own fields; each
sense keeps its sources in brackets as written. Each homograph block (its own `data-key`) is an entry of its own.

**Kept** like every online answer (`<root>/dictionary/online/fa/dehkhoda/`), with `"via"`: `"your browser"`
(the extension) or `"the app"` (its own view; the page posts `by`), said on the entry, the
page's address and the day; on this install only, in no pack, export, copy or sync. A kept entry shows **Read again**
(the same press). An `absent` is remembered for a day, as for the others. The entry's id is
`online.dehkhoda:<word>[#k]`; its Translate and Gloss with Parseh are those of any entry.

**The app's part** (the Android repository builds it; nothing of it is in Parseh's pages but the call above):
`ParsehApp.onlineDictionary.lookUp(site, word)` opens a full-screen view of the site's own page for that word only,
with its own bar ("Dehkhoda · <word>", ✕). It loads nothing from loopback or the app's host, opens no window and
offers no download. It does not change how it presents itself to the site: it sends the System WebView's own user
agent.

- **Where it goes.** The top page stays on the site's own host, whatever the request's method. Once the list is
  shown, it stays on the word's own page only, and follows no link the person taps.
- **Frames.** A check's widget may come in a frame from a host of its own. That frame loads, takes touches and the
  keyboard, and may move on a tap, from any public http(s) host. The view's own cookie store takes third-party
  cookies, which such a widget may need. Parseh's own WebView never takes them.
- **Its web data.** The view's cookies and storage are kept from one view to the next while the app runs, so a
  check passed once is not met again at every word. They are wiped when the app is started again, and when the
  last view closed more than 24 hours ago. The cache, form data, history and HTTP authentication go at every close.
  The store is the view's own: nothing of it reaches Parseh's pages or the device's Parseh.
- **The deadline.** The open counts as the person's first touch. If neither the list nor "No results found." is
  there 90 seconds after the person's last touch or key in the view, the view gives up, and it never waits more
  than 5 minutes after the open. The press then answers unreadable.

As soon as the container holds entries or "No results found.", the view captures once, in the shape above, closes,
and resolves. The page then posts the capture to the route. The app's download of dictionaries needs nothing new
from the app: the device fetches the same files through its own serve.py, as in "On a device" below.

## An entry

`GET /dictionary/api/entry?lang=<code>&id=<entry id>` gives the Entry of `owndict.entry(code, id)`
(the senses in the page's order, the entry as the dictionary has it) as it is: `headword`, `pron`, `prons`, `hint`, `pos`, `kind`, `labels`, `under` (the entry a unit
belongs under), `senses` (each `n`, `definition`, `labels`, `gov`, `examples`, `cited` [{text, ref, trans}],
`synonyms`, `antonyms`), `related` [[rel, word]], plus:

- `units`: the longer entries that hold the headword (as in search, part 3);
- `source`: as in search's `sources`;
- `sentences`: every text of the page that can be translated or glossed, in the page's order, each
  `{"key": "s<sense n>" | "s<n>.e<m>", "text", "hash", "lang"}`. `hash` is the SHA-256 (hex, first 16) of the text
  after NFC and trimming. The translations and glosses are keyed by it. `lang` is the language the text is written
  in: a definition's is the one its dictionary explains in (`explained_in`: English for a bilingual dictionary's),
  an example's is the headword's. Translate, Gloss with Parseh, sending to a computer and the review act
  only on the texts in the headword's language (`dictdoor._work`, and `sents` in `lib/dictdoor.js`); the word links on
  each text in its own.
- `kept`: what is already kept for these sentences, `{"translation": {hash: {...}}, "gloss": {hash: {...}}}`
  (below), so that a revisit draws them at once.

Pages: `/dictionary/` (your languages first, each with its installed sources and a search box), `/dictionary/<code>/`
(the search, `?q=` filled in), `/dictionary/<code>/e/<entry id>` (an entry). A related word, a synonym, an idiom and
a word of a definition each lead to its own search or entry.

## Translating

The page translates the entry's sentences into `to` (the reader's language for the pair, chosen on the page and
remembered per language) through the page's seam, `ParsehMT.reading` (lib/mt.js), which runs whichever translator is
installed for the direction, in the page or on the server, and falls back to the next one. The page then posts what it
got to `POST /dictionary/api/keep {"lang", "id", "to", "kind": "translation", "items": [{"hash", "text", "by"}]}`,
and it is kept per (pair, hash). `ParsehMT.has` is asked first; where it answers nothing:

- **On a device with no translator for the pair** the page offers **Send to <computer>**, and each sentence becomes
  one job of the existing kind `translate` (`lib/syncjobs.py`, the Words door's way: `wordsafter.where`, `ask`,
  `follow`, `cancel`), offered to the computer chosen. On a computer the same choice is drawn only where a paired
  one can translate the pair too (a0.8.8).
  - Doors: `GET /dictionary/api/where?lang&to` (the paired computers and whether each can), `POST
    /dictionary/api/send {"lang", "to", "id", "kind": "translate", "computer", "keys"}` -> `{"jobs": [{"hash", "job"}]}`,
    `GET /dictionary/api/follow?jobs=<id,...>`, `POST /dictionary/api/cancel {"jobs"}`.
  - What comes back is kept as a translation made here would be.

A kept translation: `{"text", "by": {"name", "caution"}, "at"}`. It is shown under its original, the translator
named, with the words "machine translation".

## Each dictionary's credit, whole

Wherever the door names an own dictionary (its block on a search, the source line at the foot, an entry's source
line, the same word in another dictionary) it gives the source's `credit.by` from lib/languages.json in its own
wording, never shortened (`by`). A licence may ask for it: the Ministry of Education's Revised Mandarin Chinese
Dictionary (zh.moe, CC BY-ND 3.0 TW) asks for its sentence with the version. The door shows such an entry as stored,
in traditional characters, with nothing converted to simplified and nothing cut. A simplified query finds it by
another spelling of the same letters (`variant`, core's `letters.variants`, the step `resolve.find` takes first):
书 finds 書, and the page says "script: the traditional spelling". The door asks `owndict.entries` with
`quoted=True`: it shows each entry whole with its credit, which a `"derive": false` source allows.

## Arabic: found through its analyzer

Arabic's own dictionaries are reached through the analyzer. Measured by the forms lane (2026-12-25) on the dict
lane's 2,000 Arabic running words, the Arabic Wiktionary leaves 12.9 % unfound without the analyzer and 7.1 % with
it, and Wikidata's lexemes leave 22.7 % and 16.9 %. No further rule for Arabic's endings is added (a blind reader
held 55 % of the broader rules' answers wrong). So on an install without the Arabic analyzer every Arabic search,
found or not, opens with a line that says so (`notice`, `dictdoor.NEEDS_ANALYZER`), with *Linguistic analysis…*
on a computer and the words "on a computer" on another device.

## Glossing

`POST /dictionary/api/gloss {"lang", "to", "id", "keys"?}` glosses the sentences not yet glossed (all of the entry's,
or `keys`), those written in the headword's language. On a computer a press takes every such text; a device sends at most `GLOSS_MAX`
(40) texts a job.

- **On the measured pace** (the coordinator, 2026-12-26: the two translators' line takes about 5.5 s a sentence on
  the owner's set-up; Dehkhoda's ساختن has 921 sentences). Before a press the page asks `GET gloss-estimate`, which
  says the time from the pace the reader's own glossing keeps for the pair and what is installed (`glossjob.pace_kept`,
  the signature `glossjob._signature`), floored by a writing model's seconds a sentence. A press longer than
  `ASK_ABOVE` (120 s), or one not timed yet ("Parseh has not timed glossing Persian into English on this computer
  yet…"), asks first with **Start** and **Not now**. The result card's one sense starts at once: the cheap first press,
  which times the pair. While it runs the page says "Glossing 12 of 589 sentences with Parseh · about 50 minutes
  left" with **Stop** (`POST gloss-stop`, `tasks.stop`): the sentences glossed are kept, and the next press goes on
  from there. The time left (`_seconds_left`) is the pair's kept pace, and once the press has timed 90 s and 8
  sentences of itself, its own pace over its last 4 minutes where that is slower: a fast start (sentences that pass
  in no time) never promises what the rest breaks, so the time said does not grow from 6 to 17 minutes as the
  average since the start did (driven 2026-12-26). A press counts and times only the sentences still to gloss, and the
  estimate says how many it leaves, in two lines: "About 17 minutes for 263 sentences on this computer. 50 are
  already glossed and not counted.", then quieter (`say_more`) how it was reckoned ("Reckoned from the last gloss,
  with what is installed."), with the quick ones there too. Every press that ended, whole or stopped,
  keeps its pace from its own task record, whether or not a page watched it (`_pace_from_presses`), by its FRESH
  words only (`_press_kept`, `presses.json` beside the kept glosses): a sentence glossed again with the same
  translators (its record's `made.line` is this install's signature) is quick -- 263 in 54 s on the look server, against
  4.4 s a fresh one -- so it is timed at `QUICK_S` (0.25 s), said apart on the quieter line ("12 of them are glossed again with the same
  translators, which is quick."), and never counted in a pace; a Gloss again whose fresh words were not kept leaves no pace.
- **What is missing, before the press.** Where the translators the pair's quality was measured with are not all
  installed (`glossladder.ladder`, the install card's own answer), the estimate's `needs` says that the gloss would be
  word by word, with **Install what this pair needs**: `/settings/reading-help/#glossing-fa-en` (on a device
  `/m/settings/reading/#glossing-fa-en`), the pair's card drawn first whether or not the shelf has a book of it. With
  no pair on the shelf and none asked for, Settings' "Glossing by Parseh" offers a language to choose.
- **Which way it was made** (`store_gloss`): `alone`, no translator at all; `measured`, every sentence made by the two
  translators' line (`glossing.line_for` joint), which writes each chunk's doubt record. "translator" among the
  record's levels does not say it: the old word-by-word line has it too. A gloss not measured says "Glossed word by
  word from the dictionaries: no translator was used when it was glossed, so it may be hard to
  follow.", and where this install now runs the line, **Gloss again** offers it with the reason "it reads the
  whole sentence now, not word by word" (the page never says "line": the word is ours, not the reader's).

- **Through the sentence store** (the pages lane's `lib/texts.py`, docs/texts.md): each definition and example is
  split into its sentences by `texts.split`, by the abbreviations of the language it is written in, and handed to `texts.gloss_sentences(code, to, sentences,
  "dictionary:<entry id>")`. The store cuts them (`texts.chunks`, the cut a book added and glossed by Parseh gets),
  glosses them one a call on the engine's own line, writes each sentence's translation where a translator is
  installed, and stamps each record with what made it (`made`: levels, line, lexicon stamp). **The door cuts nothing
  and keeps no gloss of its own.** The answer names the store's task; the page follows it at
  `GET /dictionary/api/glossed ?lang&id&to&task` and draws what `texts.sentence` holds. A sentence glossed in a text,
  in this entry or in another is glossed once, and the entry names its sentences so the store's tidy-up keeps them.
- **A gloss kept when the sentences were cut otherwise** (up to a0.8.10) is still the text's: shown whole, with its
  corrections, and counted as glossed (`texts.shown`, docs/texts.md). **Gloss again** is offered with the reason "its
  sentences are cut better now", unless a sentence only the old split has was corrected.
- **The translation above the chunks** is the record's (the translator's name shown), unless **Translate** kept one
  for that text in the door's own store, which comes first.
- **What made it.** A sentence glossed when no translator was installed for the pair says so under its chunks
  ("Glossed with the dictionary alone…", with *Install what this pair needs* → Settings → Reading help). Where this
  install could now do better (a level installed since, the dictionaries changed, no `made` at all) the line names why
  and offers **Gloss again**: the reasons are the store's own (`texts.better`, with `texts.here` asked once for the
  entry), and the press hands those sentences to `texts.gloss_sentences(…, again=True)`, which glosses anew what
  Parseh glossed (never a person's) and keeps the old record until the new one is written; a device sends it as the
  gloss job with `again`.
- **On a device** Parseh's engine never runs, whatever the device holds (and on a computer that cannot gloss the
  pair the store raises): the door answers as every lendable door does
  (`lib/jobs.js`): "Send to <computer>" makes one `gloss` job with surface `sentences` (the same sentences and
  source). On a computer that can, the entry's **Where Parseh glosses** says before the press where it runs
  (a0.8.8; `docs/sync.md`, *Where a job runs*), and the glosses' `on` which computer made them. The computer glosses into its own store; the records come back by sync (`textsent` units), and the page
  draws them as they arrive, saying meanwhile where the job is.

The page draws a glossed sentence as the reader's glossed line: each chunk with its meaning under it, the sound
where the language gives one, and the vocabulary line. A chunk whose stored doubt says Parseh was not sure carries
the pages lane's quiet mark.

## The review by an AI assistant

An entry's glossed texts are a surface of `lib/glossreview.py` like a short text's: `"entry"`, where
`"<code>/<gloss>/<entry id>"`. Its sentences are the ones Gloss with Parseh kept in the sentence store under the
source `dictionary:<entry id>`. The entry's page shows **Have an AI assistant review the glosses…** wherever
Parseh glossed any of it, doubted or not (a0.8.8), and while a change of the review can still be taken back (`entry`'s
`review`: `{"chunks", "changes"}`; never on a device, where the folder cannot be made). It opens the dialog a book, a video and a text
open (`lib/glossreview.js`), through `POST /dictionary/api/review/<state|prepare|open|take|remove|back>` with `{lang,
id, to}`. Parseh hands over the folder and never launches the agent. It takes the answers back, and each change is
listed with Take back. An entry of a dictionary marked `"derive": false` (`owndict.whole_only`) is refused, never
reviewed.

## On a device (app mode)

The app runs Parseh's own server on the device, so the door there is the same code reading the device's own
`dict/`.

- **Getting a dictionary.** Settings → Reading help on the device lists each own-language dictionary the language
  declares. Each shows the size to download, the size on disk once it is here, and Get, Update (where the file was
  built by older rules or the source is newer) and Remove. They go through the same routes as the computer's Reading
  help (`/lookup/api/plan`, `/lookup/api/getown`, `/lookup/api/dropown`, the body naming the source `{"key": "fa.wiktionary"}` as the computer's page sends it). Free space is asked
  (`ParsehBridge.freeSpace`) before a download starts. The file is fetched from its source and built on the device;
  nothing comes from a paired computer.
- **Reading.** Search and the entry page read the local file only. They work with nothing else reachable.
- **Translating** uses a translator on the device where the pair has one, otherwise the `translate` jobs above.
- **Glossing** is always sent (the `gloss` kind above).
- **What a device holds:** `dict/<code>.own.<key>.db` (as fetched there), and the kept translations and glosses in
  its own store (`<root>/dictionary/<code>/`, a file an entry, named by its content, never by its row: after a rebuilt
  dictionary the file is found again, a0.8.7's too, `dictdoor._found_again`): a translation sent to a paired computer is kept on the device when
  `follow` brings it back, so it reads again with no computer reachable. The store does not travel by sync in
  a0.8.7.
- **A second way to get the file: a copy from a paired computer** (below).

## A copy from a paired computer

The owner, asked whether another device may take a dictionary a paired computer has already built (2026-12-25):
**"Yes, allow the copy".** It covers the own-language dictionaries of this door only, not the bilingual dictionary
or any other download.

- **Asked, never synced.** Nothing is copied unasked; a dictionary is still never a sync unit (docs/sync.md). Beside
  Get, each own row on Settings → Reading help (the device's and the computer's) has **Get it from <computer>** for
  each reachable paired computer that holds the file built, with its size. The size is said first and the free
  space asked, as for Get.
- **Over the pairing, no new transport.** Three ops on `lib/syncroutes.py`, called by `syncpeer.call`, the shape of
  the jobs' `jobs.blob` (`lib/owncopy.py`):

  ```
  owndict.have   {}                                        -> {"ok", "files": [{"key", "file", "size", "mtime", "meta"}]}
  owndict.digest {"key"}                                   -> {"ok", "key", "size", "sha256"}   (of the file as it is now)
  owndict.blob   {"id": key, "inner": file, "offset", "length", "sha"} -> {"ok", "size", "chunk": sha256 of the bytes}, the bytes
                                                         ({"ok": false, "error": "changed"} where the file is no longer that one)
  ```

  **What a giver answers.** Only a paired partner, over the pairing's mutual TLS (`lib/syncroutes.py` answers no one
  else). Only for the own-language dictionaries the registry declares: the key is looked up in that list and the
  path is the registry's; nothing from a request (key, file name, offset) is ever joined into a path, and anything
  else ("../config/x", an unknown key, another file name) answers `not found`. Only where the giver **accepts jobs
  from paired devices** (`syncjobs.switches()["accept"]`, Settings → Devices): the same switch, no new one; off,
  `owndict.have` answers `ok: false` and the other two give nothing. `owndict.blob` carries the stated `sha`: the
  giver gives a piece only of the file the digest was stated for (its size and time unchanged since), so a file
  rebuilt or updated there while it is copied ends the copy, in words, and nothing mixed is kept.

  `meta` is the built file's own meta table: `name`, `source`, `licence`, `url`, `revision`, `sha256` (of the dump it
  was built from), `built`, `rules`, `language`, `format`. A giving install registers the ops at start
  (`owncopy.register()`, beside `syncjobs.register()`).
- **Checked before it is used.** The pieces arrive in `<sync home>/owncopy/<key>.<sha256>.part`, outside `dict/`, each
  piece checked by its own sha256. Then the whole file is checked against the digest the giving computer stated, and
  opened read-only: its meta must name this language and this source as this install declares them (`language`,
  `format`, `licence` equal to the declared credit's), and its `rules` must be at least this install's `OWN_RULES`.
  SQLite's `quick_check` must pass. The room is asked before the first piece: the rest of the `.part`, and the
  file itself as well where `dict/` is on another disk than the sync home; too little is refused in words. Only then is it moved into `dict/` (`os.replace`, or a copy to a name the door
  never reads and then `os.replace` where the two folders are on different disks). A file built by older rules is
  refused in words: "<computer>'s copy was built by older rules (1; this Parseh reads 2): update it there, or get it
  from its source". A damaged file is dropped and nothing is written to `dict/`.
- **A cut is continued.** A connection lost mid-way keeps the `.part`: the row says how far it got, and the next
  press continues from there (after the giving computer's digest is asked again: a file rebuilt there in between
  starts over). French is 466 MB.
- **The same file whichever way it came.** Remove removes it; the credit and licence shown are the source's (from
  `lib/languages.json` and the file's meta), the same as where it was built. **Update** says why: "the source has a
  newer one" (the declared revision or rules are newer than the file's), or "<computer> has a newer one" (its
  copy's revision is newer, or the same revision built by newer rules).

The page's routes, on every install:

```
GET  /dictionary/api/copies?lang=<code>   -> {"ok", "keys": {key: {"from": [{"id", "name", "size", "revision", "built",
                                               "rules", "newer", "refused"}], "source_newer"}}, "copying": {...}}
POST /dictionary/api/copy   {"key", "computer"} -> {"ok", "copying": {key: state}}   (starts, or continues a cut one)
POST /dictionary/api/stop   {"key"}             -> {"ok"}                            (the .part is kept)
GET  /dictionary/api/copying                    -> {"ok", "copying": {key: {"state", "computer", "name", "done",
                                                    "size", "said", "resumed_from"}}}
```

`state` is `asking`, `copying`, `checking`, `done`, `stopped` (a cut, or Stop: continued by the next press) or
`refused` (with `said`, the reason in words).

The app lists `/dictionary/` among its pages (`lib/appframe.py` `PAGES`, `lib/appbridge.js` `PAGES`,
`lib/parseh.js` `MOBILE_PAGES`, the app bar's routes). The Android app adds `/dictionary/` to the shelves Back
leaves from (`MainActivity.TOP`).

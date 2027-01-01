# Online dictionaries

Some large dictionaries exist only as a web site. In the Dictionary door a person can ask one about one word, with a button. A reader of
Turkish who looks up «kitap» sees *Look up kitap in Güncel Türkçe Sözlük*, and after the press that dictionary's entry, with its name
and a link to its own page. This file says, for each such site, who made it, how it is asked, and how its answer is read.

## 1. What it is, and who reads it

`lib/onlinedict.py` reads the file. `rows` gives a language's dictionaries, `row` one of them, `ask` fetches a word, and `captured` takes a
page the person opened in their own browser. `lib/dictdoor.py` calls them for the Dictionary door (`/dictionary/`), and
`lib/dictdoor.js` draws the buttons. The switch that turns them all off is on Settings → Reading help.

- **Nothing is asked before a press**, and one press asks for one word. What came is kept on this computer only, never in an export, a pack
  or a sync. A word the site does not have is remembered for a day.
- **A language without a row** is offered no online dictionary; everything else in the door is the same.
- **A variety** gets its language's: `rows` takes `ar.egy` as `ar`.
- **A change takes effect at once**: the file is read at every call. An entry already kept stays as it was read until the person
  fetches it again.

[The Dictionary door](../dictionary.md), "Online dictionaries", is the contract with the page.

## 2. The form, field by field

| key | what it is |
|---|---|
| `about` | a note, read by no code |
| `dicts` | the dictionaries, one row each |

| field of a row | what the code does with it |
|---|---|
| `key` | a short name, used in addresses and for what is kept |
| `lang` | the language whose words it is offered for |
| `name`, `by`, `credit` | shown: its name, who made it, the credit line |
| `kind` | which reader: `json`, `page`, `list` or `capture` (below) |
| `ask` | the address asked; `{word}` is the word. A `capture` row has none |
| `page` | the address of the word's page, for the link |
| `base` | put before the address of a match chosen from a list (`list` only) |
| `encoding` | how the site wants the word encoded in its address; absent: UTF-8 |
| `read` | what the reader looks for in the answer |
| `senses_open` | for a dictionary whose senses open with a run of synonyms before the citations: `sep` parts the items, `short_most` is how many words an item of the run has at most, `citation_least` how many a citation has at least; `what` is a note |

**The kinds**, and the names each looks for in `read`:

- `json` (`read_json`): the site answers JSON. The names are the answer's own fields: `absent`, `headword`, `senses`, `definition`, `labels`, `label`,
  `examples`, `example`. `example_by` (the Turkish row) names the
  field that says who wrote an example, and `example_by_name` the field of each of its records that holds the name: shown after the
  example.
- `page` (`read_page`): a web page. The names are the page's CSS classes: `entry`, `entry_tag`, `headword`, `pos`, `item`, `definition`, `example`, `phrase`, `notes`,
  `notes_from`. `split` is the mark between senses, `absent_text` the site's words for "no such entry". `embedded` says where the entry is
  when the page carries it inside a script.
- `list` (`read_list`): a page that is one entry, or a list of matches to choose from: `entry`, `headword`, `pos`, `item_in`, `label`, `example_in`, `list_marker`, `list_link`.
- `capture` (`read_capture`): Parseh never asks the site. The person opens the page, and the browser extension or the app hands over what is on it. `dictionary` lists
  the name of the wanted dictionary as the site writes it, `split` the mark between senses.

A page that does not have the shape expected is called unreadable. Nothing is guessed from it, and nothing is kept.

```json
{"key": "tdk", "lang": "tr", "name": "Güncel Türkçe Sözlük", "by": "Türk Dil Kurumu",
 "credit": "Güncel Türkçe Sözlük, Türk Dil Kurumu (sozluk.gov.tr)",
 "kind": "json", "ask": "https://sozluk.gov.tr/gts?ara={word}", "page": "https://sozluk.gov.tr/",
 "read": {"absent": "error", "headword": "madde", "senses": "anlamlarListe", "definition": "anlam", "…": "…"}}
```

## 3. How each file was made, and where it stopped

| file | made | from | by, and on what evidence | where it stopped |
|---|---|---|---|---|
| `onlinedicts.json` | 2026-12-25, a0.8.7: four rows (21be878c), the Catalan one mended (91d0d2d9), Persian added (a17825d3); `senses_open` on 2026-12-26 (e499d43d) | a survey of the dictionary sites of the twelve languages and of what each allows | the survey and the rows by an AI session, the choice by the owner; the Catalan site was asked live once more, the Persian one read from saved pages | five dictionaries. The owner chose "The recommended set" and no other |

| dictionary | language | kind | what was found while making it |
|---|---|---|---|
| `tdk`, Güncel Türkçe Sözlük | Turkish | `json` | the site answers in JSON |
| `tlfi`, Trésor de la langue française informatisé | French | `page` | the entry is inside a script of the page |
| `dcvb`, Diccionari català-valencià-balear | Catalan | `page` | the live site wants words in ISO-8859-1; one page holds several headwords spelled alike |
| `doha`, the Doha Historical Dictionary of Arabic | Arabic | `list` | a word can lead to a list of matches |
| `dehkhoda`, the Dehkhoda dictionary | Persian | `capture` | the site checks that a browser is asking, so Parseh does not ask it. Read from four saved pages: one with 3 entries, one with 15, one of a single entry with 80 senses, one with no entry |

`senses_open` was set on the 56 senses of one long Persian verb (ساختن): the items of the opening run have one to four words, the citations eight or more.

Not recorded: how many words of each site were tried; how often a site's answer is unreadable.

## 4. Making one for a new language

1. **Read the site's terms first**, and its robots file. The rows here are sites that allow, or do not forbid, one word asked on a person's
   press. A site that forbids automatic reading gets no row. The owner decides which sites are asked.
2. Open a word in the browser and see what comes: JSON, a page, or a list of matches. Choose the `kind`.
3. Save a few answers by hand: a plain word, a word with several entries, a word with an accent, a word the site does not have.
4. Copy the row of the same kind and write the site's names in `read`. Set `encoding` if a word with an accent is not found.
5. Add the dictionary to the list in `tests/smart/fn/dictionary-online.py` ("the chosen four and dehkhoda and no other"), and a test with a made-up
   answer of the site's shape. The tests never ask a live site: do not copy a real entry into them.

Run `python3 tests/smart/run.py dictionary-online dictionary-online-capture`. Then open `/dictionary/`, look up a word of the
language and press the button. You should see the headword, the senses one by one with their examples apart, the credit and the
link. Try a word that does not exist: it must say that the dictionary has no such entry, not that it could not be read.

The language's type matters little. What matters is the headword: a site may want the plain form, without vowel marks
or with accents in its own encoding.

## 5. Enlarging one language's file

A language may have several rows; each gets a button. To mend one, look for words where the entry is cut wrong: a sense that holds two, an
example taken for a definition, a note shown as a sense. Correct `read`, or the reader if the site has something no name covers.
Nothing here changes what Parseh's own glossing writes, so no blind reading is asked; the tests above and your eyes on ten words are.

A site changes its pages without telling anyone. When a dictionary begins to say *unreadable*, compare a new page with the names in `read`.

### What is left, language by language

What the survey of 2026-12-25 found where there is no row. Terms change: read them again before acting.

- **Hindi**: the *Śabdasāgara* site asks not to be read by programs and forbids reuse without permission; another site finds words only by their romanised spelling.
- **Spanish**: the Academy's dictionary refused the request (403). Its terms were not checked.
- **Italian**: Treccani forbids mining and downloading; De Mauro reserves all rights.
- **German**: the DWDS interface gives no definitions, and automatic use needs permission; Duden reserves data mining.
- **Catalan** has one; the Institute's normative dictionary (DIEC2) forbids it.
- **French** has one; the Academy's forbids automatic reading.
- **Chinese**: the Ministry of Education's dictionary can be downloaded, so it belongs with the dictionaries installed on the computer, not here.
- **Japanese**: Kotobank is for personal use and may not be stored; the terms of Weblio were not found.
- **English**: Merriam-Webster needs a key and allows 1,000 questions a day; American Heritage reserves all rights.
- **Turkish**: the author of an example is in the answer and is not shown (`example_by`). Mend: let `read_json` read it.

## Not yet a file alone

For a site of a kind that exists, the row is enough for the program; only the test's list must grow. Three cases need code:

- **A site of another shape**: a new reader beside `read_json`, `read_page` and `read_list` in `lib/onlinedict.py`, named in `READERS`.
- **Another site read in the person's browser**: its entry in `extensions/parseh-link/sites.js`, its address in `extensions/parseh-link/manifest.json` and in `DICT` of
  `extensions/parseh-link/access.js`, a new signed extension, and the same in the Android app. `read_capture` is written for a page that names several
  dictionaries, one of which is wanted.
- **`senses_open`** covers one habit, synonyms first and citations after. A dictionary that opens its senses otherwise needs its own rule in `opening_run`.

The smallest change is to choose a site that answers in one of the four ways.

## 6. Which languages have it

Five of the twelve languages have one: Turkish, French, Catalan, Arabic and Persian. That the other seven have none is the
owner's choice of 2026-12-25, made on the survey above: no site was both good and free to be asked.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | لغت‌نامهٔ دهخدا |
| Arabic | `ar` | معجم الدوحة التاريخي للغة العربية |
| Italian | `it` | — |
| Japanese | `ja` | — |
| French | `fr` | Trésor de la langue française informatisé |
| German | `de` | — |
| Turkish | `tr` | Güncel Türkçe Sözlük |
| English | `en` | — |
| Hindi | `hi` | — |
| Spanish | `es` | — |
| Chinese | `zh` | — |
| Catalan | `ca` | Diccionari català-valencià-balear |

Without one: `it`, `ja`, `de`, `en`, `hi`, `es`, `zh`.
<!-- languages:end -->

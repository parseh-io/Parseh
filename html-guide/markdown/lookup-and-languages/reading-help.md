---
title: The reading-help page
weight: 1
description: Settings → Reading help (/settings/reading-help/) — what each language has and could have, sizes before anything is fetched, a bar with the time left, stopping, rebuilding and removing dictionaries, component packs, corpora, translation models and the synonym table, and whose work each one is.
---

Between pasting a text in and finishing its glosses lie weeks, and during
those weeks most chunks of a book or a video have nothing under them. The
page **Reading help**, in **Settings**, sets up everything Parseh can offer
in the meantime. It is the same page for books and for videos, and it is
laid out by language: a card for each language on your shelf, saying what
it has and what it could have.

![The top of the reading-help page: the doors of Settings, the space kept and the space free, and the card of what Parseh glosses Persian with — the dictionaries installed, the two translators on one row with the one that is still missing, and the other parts, each with its size and its button](shots/reading-help.png)

## Getting there

| From | What you press |
|---|---|
| The hub (the Browser layout) | the door **🔍 Reading what nobody has glossed**. Its tags say what you have: **no dictionary yet**, or **1 dictionary**, **3 dictionaries**… followed by the code of every language that has one. |
| Settings | the door **Reading help**, beside **Network**. |
| Any book reader or video player | **Get a dictionary for this language →**, in the ⚙ panel's **Looking a word up** group. It is drawn even where nothing is installed, since it is how something gets installed; the **dictionary** switch in the header is only there once something is. |
| A chunk nobody has glossed | when nothing at all is installed for its language, the cloud of a chunk without a vocabulary line (in a book's **hover** mode) says *nothing glossed here yet*, and under it: “A dictionary can look these words up, a corpus can show a sentence somebody translated, and a model can read the line. **Set any of them up** — it takes a couple of minutes.” The link opens this page. The player says the same under *nothing glossed yet*, in the cloud of any phrase of the video's language that nobody has glossed. |
| **Decompose Kanji** or **Decompose Hanzi** | the dialog's **Open dictionary & component setup**, **Manage component packs and fallback coverage** and **Open setup** links, which open the page at the character components of Japanese (or of Chinese, when that is the one on your shelf) |
| The address bar | `/settings/reading-help/` on the server |

On a Parseh started on this machine with its defaults, the whole address is
`http://localhost:7654/settings/reading-help/`.

**The old address still works.** The page used to live at `/lookup/`,
and every reader built before then carries that address in its **reading
help** link, as does every copy a phone keeps. `/lookup/` now opens this
page — and `/lookup/#character-components` opens it at the character
components — so nothing has to be rebuilt for those links to keep working.

**On a phone** the page opens with the phone's own bar, as its sibling
Network does. The Mobile layout's hub has no door to it — the hub on a phone
is for reading and studying — but the reading help link of a reader, and the
**Set any of them up** of a cloud, open it wherever you are.

## Who may use it

**Any device that has been let in** may get, stop and remove anything on
this page: a phone on the Wi-Fi as much as the computer. None of it changes
who may reach Parseh, what Parseh exposes or what it runs — it puts other
people's data on this computer's disk, or takes it off again — so none of it
is kept for the computer alone. The band at the top of the page says which
device you are on and what you may do. The **Network** settings are the
other kind: each of them decides who may reach Parseh, and a phone sees them
but may not change them ([From a phone or another computer](../getting-started/other-devices.md)).

**Speech to text is not here.** Turning a video's sound into a transcript
is a tool of the page a video is added on, and it has a page of its own in
Settings, a door beside this one: [Speech to text](speech-to-text.md). This
page carries one line pointing to it, and nothing else of it.

## What Parseh glosses with: a card per pair {#pair-card}

At the top, **Glossing by Parseh** has a card for each pair of languages you
have a book, a video or a text in. It answers one question: does this computer
have what Parseh needs to [gloss that pair by
itself](../books/glossing-with-parseh.md), and if not, what is missing?

Each part has its line, with what it adds and **installed**, or a button with its
size: the dictionaries, the word analyzer, the translated sentences, the
translators (two for most pairs) and the sentence model. A last one, the writing
model, [is optional](#a-writing-model-from-its-card).

**Install what this pair needs** gets everything that is missing in one press. It
first says what that is and how big, and waits for **Install them**. Under the
parts, the card says:

- **how a text is glossed now**, with what is here;
- **how good the glosses were** when Parseh was measured on the pair, with everything installed. A pair nobody measured says so;
- **how long a page takes** on this computer, once one was glossed here.

With everything here it says *Everything this pair needs is installed*. In the
app the card only shows what your computers have: the app glosses nothing
itself.

## A card per language

**Your languages** come first: every language you have a book or a video
in, the one with the most first. Each card's header has:

- **the language**, in its own script and in English, and how many books
  and videos you have in it;
- **glossed in**, a picker: the sentences somebody translated and the
  translation model are *pairs* of languages, and the card shows the pair
  your books and videos are glossed in (English for most). Pick another to
  see — and get — that pair instead;
- **how much of it is here**: *Everything Persian can have*, *Partly: 2 of
  4*, or *Nothing yet*, and the space it keeps;
- **Get everything for Turkish** (or **Get the rest**), with what that
  costs said beside it — *at least 491 MB to download · about 520 MB kept*.

**Other languages** follow, one line each — what they have, and the sizes
that are known — with **Open** to see the whole card.

**Shared by every language** is the last card: the translation engine every
model runs in (it comes with the first model), the English synonyms, and
CJKVI-IDS, the component pack both Japanese and Chinese fall back on.

Each language can have up to seven things, and each is installed on its own:

| Row | What it gives you | What it costs, and where it is kept |
|---|---|---|
| **Dictionary**, one per language | every word of the chunk looked up: headword, how it is said, part of speech, senses, and how the word on the page was reached from it | a download of 30 MB for a small language to over a gigabyte for a large one; `dict/<code>.db` |
| **Its own dictionary**, one or two per language (since a0.8.7) | the language's words explained in the language itself — definitions, idioms, compound verbs, examples — for Parseh's own glossing and its **what Parseh chose** ([The dictionary in the language's own words](dictionaries.md#the-dictionary-in-the-languages-own-words)) | from about 20 MB to several hundred built; `dict/<code>.own.<source>.db` |
| **Character components**, Japanese (KanjiVG) and Chinese (Make Me a Hanzi) | a character taken apart, as a tree | KanjiVG about 24 MB, the others about 3 MB each; `components/<pack>.db` |
| **Sentences people translated**, one per pair of languages | a real sentence and a person's translation of it, chosen because it shares the chunk's rare words | from a few megabytes (Persian–English) to 180 MB (Italian–English); `corpus/<code>-<gloss>.db` |
| **Translation models**, one row per translator this computer has, under the pair picked | the whole sentence read by a machine, with the chunk's share of it marked | each translator says its own size, where it runs and the memory it needs; the first translator's models are 20 to 55 MB a pair, plus a 5 MB engine once, in `mt/<code>-<gloss>/` and `mt/engine/`; every other translator keeps its files in `mt/<its name>/` |
| **English synonyms**, one file for every language | a table that helps the model's mark find its words | about a megabyte, from a 16 MB download; `mt/synonyms.en.json` |
| **Frequency list**, one per language | how often each word is said in film and television subtitles: the Words door ranks the language's words by it rather than by Tatoeba's sentences ([Levels and topics](../words/levels-and-topics.md)) | under a megabyte; `corpus/<code>.freq.txt` |
| **Word models**, Chinese only | what cuts Chinese into words and names each word's part of speech, in the chunk editor and the word strip; the installer fetches them, and this row fetches them where they are missing | about 76 MB; pkuseg's own folder, `~/.pkuseg` |

The dictionary is the one to get first: it is what the panel is built
around, the components use it for their meanings, the sentences of a
language written without spaces (Japanese, Chinese) cannot be cut into words
without it, and the model's mark is worked out from what it says. **Get
everything** fetches it first for that reason. But each stands on its own —
a corpus without a dictionary, or a model alone, is enough for the reader
to offer its **dictionary** switch.

**The Words door uses them too.** It makes its exercises from the
**Sentences people translated** of a pair, and gains from the dictionary
and the English synonyms when they are there
([The sentences and the practice pack](../words/practice-pack.md)). One
download serves the reader and the door alike.

**Parseh's own glossing uses them too, and does more with each.** With
a dictionary alone, [Parseh itself](../books/glossing-with-parseh.md)
glosses a word of one meaning, an idiom the dictionaries list and a
compound verb rightly, and gives a word of several meanings its commonest.
The language's own dictionary and the analyzer ([Linguistic
analysis](linguistic-analysis.md)) let it name the endings and check a unit
against the sentence; sentences people translated, or a Words pack, show
which meaning people chose beside which words; a translator adds the
meaning the sentence's translation uses; the [models](models.md) weigh a
sentence against each meaning, and, if you install one, a writing model
breaks a tie or makes a phrase natural. The sheet that starts it says what
this computer has for the language, and how long a stretch will take with
it.

Each has a page of its own in this guide:
[Dictionaries](dictionaries.md),
[Kanji and Hanzi components](character-components.md),
[Sentences somebody translated](translated-sentences.md),
[A translation model in the page](translation-model.md) and
[Synonyms for the machine's reading](synonyms.md).

## A writing model, from its card

The last part on a [pair's card](#pair-card), **Writing model**, is optional and has a button of
its own: **Install what this pair needs** does not bring it in, because it
makes glossing slower and no pair's measure was made with it. Its step names
the two things it is made of, the model's file and the program it runs in,
says which are here and how big each is, and one press installs what is
missing: the small size and its program. Install **Translated sentences**
first: Parseh tries the model on them, and lets it do only what it got right.
Where an installed model does nothing for a pair, the step says so, and what
to do about it. The other sizes, and a model file of
your own, are on [Settings → Models](models.md#a-writing-model-in-three-sizes).

## A row, and what it says

Every row says what it is for in one line, what it holds or would cost, and
whose work it is — the source and its licence, linked — on its last line.
Its state is a pill with a sign and a word, never a colour alone:

| Pill | What it means |
|---|---|
| **✓ Installed** | here, and read by every reader and player of the language. The row says what it holds — *16,942 entries · 21 MB · built 2 September 2026*. |
| **↻ Built by an older Parseh** | a dictionary built before its index was added — it reads correctly, only more slowly — or built by an older Parseh that read Wiktionary differently; the row says which. Its **Rebuild** button is the one to press. |
| **↓ Downloading · 62%** (then **↻ Building**) | on its way: a bar, how much has come of how much, and the time left — *34 of 55 MB · about 40 seconds left*. |
| **… Waiting its turn** | part of a **Get everything**, waiting for the downloads before it. |
| **○ Not yet** | not here. Beside it, a small example of what it would add, drawn the way the reader draws it, in the card's own language. |
| **! Stopped** | a download that did not finish, with why, in words — the line dropped, the source had nothing, you pressed **Stop**. |
| **– Not available** or **– No model** | this cannot exist, and why, in the translator's own words: a translator whose models go only to and from English has none for Persian glossed in Italian ([the translation model](translation-model.md)); a language glossed in itself has no sentences to translate. |

## Sounds of words the dictionary lacks

Persian's card has one more row: **Sounds of words the dictionary lacks · KaamelDict**, about 10 MB to download and
12 MB once built. KaamelDict is a list of how 116,000 Persian words are said, made at Sharif University of
Technology; it has no meanings. With it, a word Parseh's dictionary does not hold, or holds without its sound —
ادوارد, حیفا — is said all the same:

- **in a book's and a video's dictionary panel**, and on a phone's sheet: the sound, then a small outlined label,
  **sound from KaamelDict**, then *no meaning: not in Parseh's dictionary*. A word it says two ways gives the first,
  with *or …* after it. **romanisation →** in the editor's sources puts the sound into the line;
  **→ vocabulary** keeps the vocabulary line's sound empty unless you pressed **romanisation →** first;
- **in the Vocabulary list**, beside a word whose line gives no sound, with the same label. The list is drawn first
  and the sounds come after it in one request; away from the computer the list is as it always was. Copy, the
  spreadsheet and the cards keep what your line says;
- **in the Words door**: the transliteration line under a sentence, a tapped word, the dictionary's entries after
  an answer, **In the dictionary**, the Sound column of Your words and a card's reading. The line under a sentence
  draws a sound the list gives in two ways, or makes from a word of the list with an ending, in italic, as every
  guess of the line; its sheet names KaamelDict. A practice pack carries those sounds, so a phone and the app
  show them without the list.

The list never changes a sound your dictionary gives, nor the line's own rules (*kār-hā-ye*, not *kāre-i*). For a
name the translation shows, it gives way to the name read from the translation when its vowels cannot be that
name's — کلی is *kolli* "general" in the list, *keli* for Kelly. **Remove…** takes it away, and every place says
again what it said before.

## The sentences and their sources

**Sentences people translated** holds Tatoeba's sentences and, for the
Words door only, sentences from other collections: CoVoST 2, African
Storybook, Global Voices, Mizan, Mozilla Common Voice and others, as the
pair has them ([The sentences and the practice pack](../words/practice-pack.md)).
The row credits every source it holds, Tatoeba first, each with its
licence and the citation it asks for, and links to the
[Licences](../reference/licences.md) page; a row not yet got credits what
it would fetch. Its facts say how many sentence pairs there are and how
many came from each source; in the app the parts open under the total.

**Get it** and **Rebuild** first show the choice, even when the size is
known: Tatoeba's sentences are always taken, and each other collection has
its tick, licence, size, number of sentences and where it comes from. The
download said follows the ticks. It is the same choice as on the Words
pair's page: what you leave out on one is left out on the other. A
collection offered since the sentences were fetched, or one fetched by an
older Parseh, is ticked there and marked, and the row says so in a line
(*Mizan is new since these were built: Rebuild adds it*), so **Rebuild**
is the one step.

On a phone or tablet in the app, the sentences are Tatoeba's only: the
other collections serve the practice packs a computer builds, and a
device's packs come from a computer. The sheet says so.

## The translators

A pair can have more than one translator: Parseh shows one row for each
translator this computer has, in the same order everywhere, under the pair
the card's picker names. Each row says:

- **Its name and whose models it uses.** The last line names the maker and
  links its licence.
- **Where it runs.** Inside the reader itself, or on the computer Parseh runs
  on, or, on a device, in the Parseh app. Either way the sentence stays on
  your own machines.
- **Its size before anything is fetched, and the memory it needs.** A
  translator whose one download serves every pair says so on each pair's row:
  it is the same download, fetched once and counted once in what the page
  says is kept.
- **Its licence, plainly.** A licence that allows non-commercial use only is
  said on the row in those words.
- **Get it and Remove.** They work as on every other row: the size first, a
  download you can stop and carry on. Removing a translator whose one download
  serves every pair says first that it goes for every pair.

A translator that cannot have the pair says why in one sentence and has no
button. Nothing on the page ranks the translators: they are described by
their size, where they run, their languages and their licence.

**For glossing, they are not a choice: install both.** When Parseh itself
glosses, every translator here that runs on the computer reads the whole
sentence, and each checks the other. Where a pair's glossing asks for two
(quickmt and NLLB-200, for most pairs), a heading above their rows names them and says
**All here**, **One is missing** or **Both wanted**. With one of the two Parseh glosses in
the same way, less surely; with none, it takes each meaning from the
dictionaries alone, which is much worse. Each row says whether glossing uses
it: the translator inside the reader is never used for that. **Get
everything**, on the language's card, gets both. At the top of the page, the
pair's card says the same on one row: **Translators: quickmt and NLLB-200**,
which of them is here, and one button for what is missing.

![The translators of Persian → English: a heading that says they are not a choice between them, that glossing reads each sentence with both, and that one is missing; under it a row for each translator, with whether glossing uses it](shots/reading-help-translators.png)

**Which one you are shown.** What you can choose is whose translation is
shown to you. When two or more are here for a pair, the row of that
one says **● Shown**, and each other one has **Show this one**. Pressing it
shows that translator's reading from then on, everywhere Parseh shows
a sentence read by machine: the reader and the player, Words' **Show a machine's
reading**, and the rest. A reader already open in another tab takes the new
one for its next line. Until you choose, it is the one you got last;
remove it and the next one here takes over. Each reading names
the translator that made it.

### Sizes before anything is fetched

A row not yet installed says what it would cost before you press anything:
*431 MB to download, built into about 306 MB · needs about 737 MB free while
it builds*. These are sizes measured when Parseh was made, and each says
*about*, because the sources grow.

Where nobody has measured one, the row says so — *size not measured:
Parseh says how big before it starts* — and **Get it** asks the source first,
then says, in the row, how big the download is and how much room there is,
and asks you: **Get it** or **Not now**.

**Parseh never starts what the disk has no room for.** When the space free is
less than the download needs while it is fetched and built, the row says so
instead of starting — *There is not enough room on this computer: the
Turkish dictionary needs about 737 MB free while it is fetched and built, and
412 MB are free.*

### The buttons

| Button | What it does |
|---|---|
| **Get it** | Downloads it and builds it, on this machine, in the background. Pressing it twice does not fetch it twice. |
| **Stop** | Stops a download on its way. What had come is kept: **Start again** fetches only the rest, where the source allows it. |
| **Start again** | On a stopped or failed row: gets it again, from where it stopped when it can. |
| **Rebuild** | Fetches it again and builds it afresh — Wiktionary's edits of the past year, the sentences Tatoeba has gained since, the index a newer Parseh writes. The new file is built **beside** the old one and moved over it only when it is whole, so a rebuild that stops half-way leaves the old one working. A translation model has none: it is a fixed version and would come back identical. |
| **Cut them again** | On Chinese or Japanese sentences that an older Parseh cut into words: cuts them again as today's does, with nothing to download ([why](../words/practice-pack.md#when-the-pack-is-out-of-date)). |
| **Remove…** | Asks first, in the row — *Remove the Turkish dictionary? It frees 306 MB; getting it back is a 431 MB download.* — then deletes the file (a model: its folder). It is refused while that same thing is being fetched. Nothing else changes: books, videos, glosses and cards never depended on it. |
| **Get everything for Turkish** / **Get the rest** | Says first what it will fetch and what that costs in all, then fetches each thing the language can have and does not, one after another. |
| **Stop getting everything** | Stops the one on its way and leaves the rest out. |
| **Leave it out** | On a row waiting its turn: takes it out of **Get everything**. |

![A Turkish card while everything for Turkish is being fetched: the dictionary downloading, with its bar, 6 MB of 431 MB and about seven minutes left, and the translated sentences and the model waiting their turn](shots/reading-help-everything.png)

### While it runs

A dictionary is minutes of work and the page does not have to stay open.
The downloads run on the server — **Get everything** too, one at a time, so
a phone may lock its screen — and you can go and read, and come back to find
the row where it has got to. Every page of Parseh says so in the meantime:
the **Working…** pill in its bottom corner reads, for example, *Working:
Getting the Persian dictionary*, and the hub's panel lists it with the
others —

| Row | On the Working list |
|---|---|
| a dictionary | *Getting the Persian dictionary* |
| a component pack | *Getting the KanjiVG component pack* |
| sentences people translated | *Getting the Persian–English parallel sentences* |
| a model | *Getting the Persian–English translation model* |
| the synonym table | *Getting the synonym table* |
| **Get everything** | *Getting everything for Turkish*, and which of its steps it is on |

— each with how far it has got and, seen from any other page, a link back
to this one. When it ends, a page that saw it running says *Done:* and the
same words. A failure, or a download you stopped, is not said there: it is
said in the row, in words.

## What travels, and what does not

- **Only the download goes out.** It comes from these places, and from
  nowhere else: kaikki.org for Wiktionary, Tatoeba's export site
  (`downloads.tatoeba.org`), GitHub for the three component sources and the
  frequency lists,
  the translator's model service and its engine's pinned release (both named
  on [the translation model's page](translation-model.md)), and Princeton
  (`wordnetcode.princeton.edu`) for WordNet. **Nothing about what you read
  is ever sent anywhere**: a lookup reads a file on this machine, and the
  translation model runs inside the page. Opening this page sends nothing
  either: the sizes it shows are Parseh's own; the source is asked only when
  you press **Get it** on a row whose size nobody measured.
- **What runs is pinned.** The engine is code that runs inside the reader,
  so its files are checked against the digests this version of Parseh
  carries, and refused if they differ; so are the component packs and the
  frequency lists.
- **None of it is in Parseh.** The files are other people's work under
  other people's licences, and tens or hundreds of megabytes each, so the
  toolbox ships none of them: `dict/`, `corpus/`, `mt/` and `components/`
  are left out of git, and a fresh installation has an empty page.
- **Each file carries its own licence.** Every row on the page names it,
  and every place that shows what a file says credits it underneath: the
  dictionary's entries, each translated sentence, the machine's reading, the
  components dialog.

## Whose work it is

| What | Source | Licence |
|---|---|---|
| Dictionaries | [Wiktionary](https://www.wiktionary.org/), extracted by [kaikki.org](https://kaikki.org/) (wiktextract) | CC BY-SA 4.0 |
| KanjiVG | [KanjiVG](https://kanjivg.tagaini.net/), Ulrich Apel and contributors | CC BY-SA 3.0 |
| Make Me a Hanzi | [Make Me a Hanzi](https://github.com/skishore/makemeahanzi) contributors; derived from Unihan and CJKlib | LGPL-3.0-or-later |
| CJKVI-IDS | [CJKVI Database](https://github.com/cjkvi/cjkvi-ids), based on the CHISE IDS Database | GPL-2.0 |
| Translated sentences | [Tatoeba](https://tatoeba.org)'s contributors, and for the Words door the other collections a pair has, each credited on its row and on the [Licences](../reference/licences.md) page | CC BY 2.0 FR; each collection its own |
| Translation models and their engine | the translator's: see [the translation model](translation-model.md) and [Licences](../reference/licences.md) | each its own, said on its row; one of them allows **non-commercial use only** (CC-BY-NC-4.0), and its row says so |
| Frequency lists | Hermit Dave's [FrequencyWords](https://github.com/hermitdave/FrequencyWords), counted from OpenSubtitles 2018 ([OPUS](https://opus.nlpl.eu/)), the subtitles of [www.opensubtitles.org](http://www.opensubtitles.org/); as OPUS asks, P. Lison and J. Tiedemann, 2016, *OpenSubtitles2016: Extracting Large Parallel Corpora from Movie and TV Subtitles*, LREC 2016 | CC BY-SA 4.0 |
| Synonyms | [WordNet 3.1](https://wordnet.princeton.edu/) (Princeton University) | the WordNet 3.0 licence: free redistribution and modification, its notice kept |
| How Persian words are said | [KaamelDict](https://huggingface.co/datasets/MahtaFetrat/KaamelDict), Mahta Fetrat Qharabagh, Zahra Dehghanian, Hamid R. Rabiee (Sharif University of Technology) | GPL (its card names no version) |

A component pack keeps its own licence, attribution, upstream revision,
source address, checksum and notices inside it; those terms go on applying
to the converted data, so keep them if you pass a pack on.

## How the reading help works

What the dictionary shows is **every sense a word can carry**, which is not
the same as the one your sentence wants: it is a reference to read past a
chunk with, never a gloss. It appears in its own panel, only where nobody
has written a vocabulary line. One switch in the header of every reader and
every player turns the help on — it is there as soon as any one of the
dictionary, the sentences or the model is installed for that language — and
it can be turned off there without coming back here. A reader without any
of it is exactly the reader it has always been.

**Why a dictionary is not enough.** A dictionary lists every sense a word can
carry and cannot say which one your sentence means — شیر is lion, faucet, tiger and milk. So the panel can also
show a **whole sentence** that a person wrote and another person translated,
picked because it shares the rare words of the chunk you are looking at. It
is not a translation of your line and never pretends to be: both sides are
shown, with the words they share named under them. Coverage is very uneven,
and so is the size: Italian–English is 719 000 sentence pairs and 180 MB,
Spanish–English 283 123, Persian–English 8 454 and a few megabytes — two
orders of magnitude between the ends of that list, and a thin pair simply
finds a sentence to show you less often.

**A machine reads the sentence itself.** Where the dictionary reads the
words and the corpus finds a sentence like yours, a **translation model**
reads your sentence. It is not a chat model and there is nothing to
configure: one job, no prompt, no address, no key, and the same answer
every time. It runs as WebAssembly *inside the reader*, so the line being
translated never leaves this machine and Parseh gains no dependency to run
it. Whose engine and models they are is on
[the translation model's page](translation-model.md): tens of megabytes a
pair, against gigabytes for a general model.

**It reads the whole sentence, not the chunk.** A chunk is a fragment by
construction, and a fragment translated alone comes back as one —
مثل ایران با هم on its own gave “The
parable of Iran with Hem”, three words each defensible and a sentence about
nothing, while the sentence holding دوباره
می‌سازمت، وطن came back “I will rebuild you, my country…” — the near
future and the attached *you* that the fragment lost. So the sentence is
shown entire, with the words of it that look like your chunk's marked inside
it and named under it — a guess, since the engine offers no word alignment,
and drawn as one. Nothing is pressed: the reading is already in the panel
when it opens, because the sentences ahead of you were translated while you
read. It is labelled *a machine's reading*, and is never written into a
book. Today's translator trains its pairs **against English** rather than
against each other, so Persian glossed in English has a model and the same
book glossed in Italian has none — a pair that cannot exist is never offered one.

**Which words of a reading are the chunk's.** The engine gives no word
alignment, so the panel's guess at which words of a machine's reading are
this chunk's works from what the dictionary says the chunk's words mean.
Where the model chose a different word for the same idea — *begin* where
the dictionary says *start* — nothing in the reading matched, and the guess
used to say nothing at all. The synonym table is the same idea one step
further: which English words are synonyms of which, from WordNet. A synonym
is real evidence and is used, but weaker than the word itself — an exact
match always wins over one — and it is admitted alone only from a word's
own first, most common sense, never a stray one three senses down.

**A character taken apart.** The component packs hold only the trees of
Japanese and Chinese characters — which parts a character is written with,
and the parts of those parts. Meanings come from your dictionary; without
one, the trees still work. KanjiVG is the one for Japanese and Make Me a
Hanzi the one for Chinese; CJKVI-IDS is the fallback both use where the
preferred pack has no entry. Downloads happen once, and taking a character
apart works offline.

{{< details summary="For the command line" >}}
Every **Get it** and **Rebuild** above is also a script, and does exactly
what the button does; running it again for something already installed is
the **Rebuild** (the synonym table wants `--rebuild` for that, since without
it the script only says the table is there). Run them from Parseh's folder
with the Python Parseh runs on:

```bash
python3 lib/getdict.py                     # which dictionaries are installed
python3 lib/getdict.py fa                  # get Persian's (the button "Get it")
python3 lib/getdict.py --all               # every language's
python3 lib/getdecomposition.py kanjivg    # or makemeahanzi, or cjkvi
python3 lib/getcorpus.py fa it             # Persian sentences glossed in Italian
python3 lib/getmt.py fa en                 # the Persian-to-English model
python3 lib/getsyn.py                      # the synonym table (--rebuild, --remove)
```

**Remove…** is a button only, apart from the synonym table's `--remove`.
Otherwise it is the same as deleting the file yourself while nothing is
fetching it: `dict/<code>.db`, `components/<pack>.db`,
`corpus/<code>-<gloss>.db`, or a model's whole folder `mt/<code>-<gloss>/`.
{{< /details >}}

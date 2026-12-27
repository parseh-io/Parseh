---
title: Dictionaries
weight: 2
description: Getting a language's dictionary, the dictionary switch in every reader and player, and the panel it opens under a chunk nobody has glossed.
---

A dictionary is the first thing to install for a language you are reading
before its glosses exist. It looks up the words of a chunk nobody has
glossed and shows, under that chunk, what each one can mean — in a panel
that says plainly it is **not a gloss**.

## Getting one

1. Open the [reading-help page](reading-help.md) (**Settings → Reading
   help**, `/settings/reading-help/`). The card of the language you are
   reading has a **Dictionary** row; a language with nothing on your shelf
   is one line under **Other languages** — press **Open**.
2. Press **Get it** on that row. The row says the size beforehand; where
   nobody has measured it, Parseh asks the source first and says how big it
   is before it starts.
3. Watch the row. Parseh downloads Wiktionary's own extract for that
   language, from kaikki.org, and builds a database out of it, with a bar
   and the time left. The download is 30 MB for a small language and over
   a gigabyte for the largest; a minute or two on a fast line, longer for
   the large ones. **Stop** keeps what has come, and **Start again** fetches
   the rest.

When it is done the row says how many entries it holds, its size, where it
came from and when it was built — Persian's is about 21 MB built, German's
over 300 — and from then on a reader or player of that language, opened or
reloaded, has a **dictionary** switch in its header.

**Rebuild** fetches it again: that is how you pick up a year of Wiktionary's
edits, and how a dictionary built by an older Parseh gains what a newer one
reads from it (the labels that put the likely sense first, the forms a verb
entry is made from). The old file keeps working until the new one is whole.
**Remove…** asks, in the row, what it frees and what getting it back costs,
then deletes the file.

## The dictionary in the language's own words {#the-dictionary-in-the-languages-own-words}

The dictionary above explains every language's words in English. Since
a0.8.7 a language can also have **its own dictionary**: its words explained
in the language itself, by the Wiktionary written in it — the Persian
Wiktionary for Persian, the Turkish one for Turkish, and so for Arabic,
Italian, Japanese, French, German, Hindi, Spanish, Chinese and Catalan.
Turkish has a second, **KeNet**, the Turkish WordNet; Arabic a second,
**Wikidata's Arabic lexemes**; and Chinese a second, the **Revised Mandarin
Chinese Dictionary** of Taiwan's Ministry of Education, in traditional
characters. The Ministry's licence (CC BY-ND 3.0 TW) lets its entries be
shown only whole and credited, so Parseh shows them as the Ministry wrote
them and never cuts, rewords or translates them. English needs nothing more: its dictionary
is already written in English. Each is a row of its own in the language's
card on [Reading help](reading-help.md), after the dictionary.

- **What it holds.** Each sense's definition with its labels and examples;
  the idioms, compound verbs and proverbs, each with a definition of its
  own; the word's related and derived words; how it is said, where the page
  writes it.
- **What it is for.** It is a witness for
  [Parseh's own glossing](../books/glossing-with-parseh.md): its definitions,
  read with the sentence, say which meaning is meant, and its idioms and
  compound verbs say which words go together. Its definition is shown in
  **what Parseh chose in this sentence**
  ([Reading unglossed chunks](../books/unglossed.md#what-parseh-chose-in-this-sentence)).
- **What it costs.** From about 20 MB (Persian) to several hundred
  (French, 755 MB to download and about 490 MB built); the row says it
  before anything is fetched. It is built here, like the dictionary:
  **Stop** keeps what came, **Remove…** takes it away.
- **Whose work it is.** Each row and the licences page name it: the
  Wiktionaries under CC BY-SA, KeNet under its own, Wikidata's lexemes
  under CC0, the Ministry's dictionary under CC BY-ND 3.0 TW.

The app has the same rows, in its own **Reading help**: "In Persian ·
Persian Wiktionary" and so on, each with its size, Get and Remove. A
device needs its own copy for the [Dictionary door](dictionary-door.md),
which reads it with nothing else reachable. Its glossing it still leaves to
the computer, and receives by sync what the computer wrote.

### The lookup: the established one, the new one, or both {#the-lookup}

Two lookups bring a word as written back to its entry in the language's own
dictionaries. **The established one** finds the word as written, its
redirect and the dictionary's own form rows. **The new one**, still being
improved, also finds spelling variants, the forms the bilingual dictionary
lists, the analyzer's base form and the endings taken off: it finds more
inflected and variant forms, and sometimes the wrong entry. Each language
has a default: French, Catalan, Italian and German take the new one, whose
work for them is complete; Turkish takes it where its word analyzer is
installed; every other language takes the established one, its new lookup
not finished yet. The choice is made per language on the language's card
in [Reading help](reading-help.md), "Dictionary lookup for …", and in the
app's **Settings → Languages**. It follows you to your other devices.

- **The established one.** Every word is looked up by it.
- **The new one.** Every word is looked up by it.
- **Both.** Wherever a word is looked up and shown to you, both answers are
  given where they find different entries: the language's default first,
  the other under its own name. Where they find the same, you see one answer.
  What takes one reading to act, a gloss Parseh writes, a practice pack, a
  link, takes the language's default.
- **What the other lookup finds.** Under any answer, whatever you chose, a
  small button asks the other lookup for the same words there and then. It
  says what that one finds, or that it finds the same. Nothing is kept.
- **Where the choice acts.** In the Dictionary door, in a word's meaning in
  a book's or a video's panel (and the app's sheet), on a word you tap in a
  Words exercise, before the answer as after it, and in Parseh's own
  glossing. A gloss Parseh writes and a practice pack are not changed by
  "both". For French, Catalan, Italian, German and Turkish, a word you tap
  in a book or a video is answered by the established one unless you choose
  "new" or "both", whatever the language's default elsewhere: the two differ
  there in too few words to change the default.
- **No button where it cannot matter.** An answer that neither lookup was
  asked for, such as a phrase the dictionary has whole, has no button: it
  could only say "the same".

The button is under the dictionary's answer in a book's word panel and in a
video's, on a computer and in the app's sheet; under each search of the
[Dictionary door](dictionary-door.md); and in the Words door's cloud after
an answer. A language with no new lookup at all, English, has no button:
there is nothing to compare. A book built before a0.8.7 has the button in its
word panel too, with no rebuild; the dictionary block of its gloss-writing
help ("sources") gets it only once you press **rebuild the reader**.

## Written entries (an AI model's) {#written-entries}

Persian, Arabic, Turkish, Hindi and Japanese come with a few thousand
**written entries** between them (Persian about 2,600, Arabic 2,200,
Turkish 1,000, Hindi 500, Japanese 350): meanings in English of words,
phrases, compound verbs and idioms that real sentences use and the
dictionaries installed do not give. They ship with Parseh; nothing is
downloaded.

- **Whose work it is.** An AI model (Claude Sonnet) wrote them for Parseh,
  from pairs of sentences people translated, and a second (Claude Opus)
  checked each one, keeping it only where it judged it right and adding a
  meaning the dictionaries lack. **They are not a published dictionary**,
  and Parseh never shows one as if a dictionary had it: wherever they
  appear they stand apart, under their own name, **Written entries (AI
  model)**, with that credit beside them. They are Parseh's own, under its
  licence; each quotes one example sentence, whose collection the
  [licences page](../reference/licences.md) credits.
- **Where you see them.** In the Dictionary door, as a source of their own
  after the dictionary in the language's own words and before the
  dictionaries online. In a book reader's or a video player's dictionary
  panel, as a block of their own under the dictionary's, headed
  *Written entries (AI model) — not a published dictionary*: a compound
  verb is shown only when all its words are in the chunk's sentence. In
  the **Vocabulary** list, as a dimmed line marked **AI** under a word's
  meaning, with only the meanings that line does not already give (never
  in what Copy, TSV or cards take). A book built before a0.8.7 shows them
  too, with no rebuild. And, where a pack is built with them, in the Words
  door ([Written entries in the pack](../words/practice-pack.md#written-entries)).
- **With no dictionary installed.** For these five languages the
  **dictionary** switch is there even before you get a dictionary: turned
  on, its panel shows the written entries alone. They do not stand in for
  a dictionary: Parseh still says that none is installed and where to get
  one. Without one, a word written in another form than its head (a verb
  with its endings, a plural) finds no written entry: only a dictionary
  brings a form back to its head.
- **What they do not do.** They never gloss a chunk. Parseh's own glossing
  does not read them.

## The switch

![A book reader's header: the glosses switch, hover, and the dictionary switch turned on](shots/reader-switch.png)

**dictionary** sits in the header of every book reader and every video
player — after **gloss** and **hover** in a book, after **keep in view** and
**✱ notes** in the player. The rest of the dictionary's switches, and the way to get one, are in the
⚙ panel's **Looking a word up** ([The ⚙ settings of a page](../getting-started/page-settings.md)),
where **Look words up in a dictionary** is this very switch. Three rules govern it:

- **It is there only when something is behind it.** A reader asks the
  server once, when it opens, whether this language has a dictionary or a
  corpus for its gloss language, and checks whether a translation model is
  installed for the pair (or, in Persian, Arabic, Turkish, Hindi and
  Japanese, has [written entries](#written-entries)). With none of these, there is no switch and no
  further request. With any one of them, the switch appears, and its
  tooltip names what it will do: *look the words up, show a sentence
  somebody translated, translate the line — where nothing is glossed*,
  shortened to whatever is actually installed.
- **It is off until you turn it on.** Off, the page draws nothing new,
  looks nothing up and hands no sentence to a translation model (the one
  thing it may still fetch is the [synonym table](synonyms.md), about a
  megabyte, when a model is installed for the pair). On, it is coloured like the other
  switches that are on.
- **It is remembered.** A book reader remembers it for that book; the video
  player remembers one setting for every video.

## The panel

**The panel is drawn only for a chunk nobody has written a vocabulary line
for**, so a finished edition looks exactly as it did. With the switch on:

- **click such a chunk** in the chunks level, whatever mode the
  reader is in, and its cloud opens on it (without the switch, the same
  click plays the subparagraph, as it always did; a chunk that has a
  vocabulary line still does);
- or, in **hover** mode, point at the chunk in the first level, and its cloud opens
  as always.

Under what is written, the cloud then holds a tinted panel:

![The cloud of a Persian chunk with no vocabulary line: the dictionary panel lists each word with its headword, romanisation, part of speech and senses](shots/dictionary-panel.png)

It is headed **dictionary — not a gloss**, and for each word of the chunk,
in order, it gives:

- the word as the text writes it (with its reading beside it, in a
  Japanese or Chinese chunk that has a word line);
- each entry it found: the headword as the book spells it (a simplified
  Chinese book shows 帮忙, not the 幫忙 Wiktionary files it under — point at
  it to be told), its romanisation, its part of speech in grey, a note
  where the entry carries one;
- for a verb, **its principal parts** on a line of their own, under the
  language's own labels — Italian *vado*, found under *andare*, gets
  *pres. vado · p.p. andato · aux. essere*. Where the forms belong to
  another verb than the headword, the line starts with an arrow to it:
  German *stand* in a sentence that ends *… von seinem Stuhl auf.* leads
  to *→ aufstehen*, because the sentence the chunk sits in is sent along
  with it;
- up to **three senses**, the likeliest first (below);
- in grey, **how the word was reached** when it was not found as written —
  *found without the marks and the case* for a vowelled Persian word, or
  the ending that had to come off first (a Persian word read as speech says
  so on its own card instead: [Spoken Persian](#spoken-persian));
- or, when nothing was found, *not found (tried …)*, naming every form it
  looked for, so that “not in the dictionary” is never confused with
  “never asked”.

A line at the foot names the source and its licence: *Wiktionary,
extracted by kaikki.org (wiktextract) · CC BY-SA 4.0*.

The panel opens at once saying *looking it up…* and fills a moment later;
the cloud is placed again when it does, so it never hangs over the chunk it
is about. Other things it can say: *the dictionary has nothing for these
words*, and *the dictionary could not be reached* when the server did not
answer. Under the dictionary's block come the other two kinds of help, when
they are installed, each ruled off from the one before: [a machine's
reading](translation-model.md) and [a sentence somebody
translated](translated-sentences.md).

In the video player the same panel appears in a phrase's cloud, under
whatever the phrase has written, and says *phrase* where the book says
*chunk*.

On a phone, in the mobile interface, the same entry opens in a sheet from
the foot of the screen instead, and not in the cloud — in a book and in a
video alike ([The dictionary, on a
phone](../getting-started/mobile-mode.md#the-dictionary-on-a-phone)).

### The likely sense first

A word may carry a dozen senses and only three fit. Wiktionary cannot say
which one your sentence wants, but it does label some senses, and the
dictionary keeps those labels: the panel puts **plain senses first**, then
the **marked** ones (figurative, dialectal, regional, slang, vulgar,
humorous and the like), then the **stale** ones (obsolete, archaic,
historical, dated, rare, nonstandard, misspellings). The order is otherwise
Wiktionary's. *Literary* and *poetic* are deliberately not pushed down —
this toolbox is pointed at literature — and neither is *colloquial*.

Where a [corpus](translated-sentences.md) is installed, it breaks one more
kind of tie: when one written word reaches two different headwords, the one
more of the corpus's sentences actually use is listed first.

A dictionary built before these labels existed still works; it simply gives
its senses in Wiktionary's order until you press **Rebuild**.

### How a form is found

A dictionary is filed by headword and a chunk is running text, so most of
the work is getting from one to the other:

- **Inflected forms.** Wiktionary lists the forms of a word, and the
  dictionary keeps them as pointers to their headword — most of the
  morphology of every language here.
- **What is written onto a word.** Some languages need rules of their own,
  and have them: Persian's and Japanese's affixes, Arabic's conjunctions,
  one-letter prepositions and object pronouns written onto the word,
  French and Italian elisions (*n'avait*, *l'uomo*), Italian's pronouns
  hung on an infinitive. Up to two pieces come off at once, the shallowest
  first, so a word the dictionary has is always found as itself.
- **A Persian prefix typed apart.** *mi-* and *nemi-* are written with a
  joiner, but often typed with a space; standing alone, they are looked up
  joined to the verb after them, and the panel shows the two as one entry.
- **Chinese spellings.** A simplified spelling is the word itself, not a
  form of it, and senses belonging to Cantonese or Hokkien are listed after
  Mandarin's.
- **Japanese and Chinese words.** A text written without spaces has to be
  cut before anything can be looked up. Where the chunk has a **word
  line** — the division into words a person checked — each word is looked
  up as written and its row goes under that word. Where it has none, the
  chunk is cut by longest match against the dictionary's own word list,
  with the inflection rules consulted as it goes (住んで reaches 住む). That
  cut is greedy and now and then visibly wrong; a wrong entry is easy to
  spot, which is why nothing cleverer is tried silently.

### Spoken Persian

Persian is written as it is said in chats, in subtitles and in the dialogue of
a novel, and the dictionary has no page for most of that: خونه, میگم,
اینجوری, دوس دارم, خاهر. For a Persian chunk the panel therefore also **reads a
word as the formal word it stands for**, and says so. There is nothing to
install and nothing to switch on, and it never changes the text of a book, a
video or a transcript: it only adds a way to the dictionary, and it lands only
on a word the dictionary has.

![The card of the spoken word خونشونه, read as خانه + شان + است: two readings under a header, each tinted, with its pill, the word it was read as, the reason in words, the pieces and the sound](shots/spoken-panel.png)

A card made this way is not an entry, and does not look like one:

- **Tinted, with a dotted edge and a pill that says *spoken*.** A guess cannot
  be taken for a page of the dictionary. A page the dictionary itself has for a
  colloquial form is drawn the same way and its pill says *the dictionary's own
  page*.
- **The word as written, an arrow, and the word it was read as**: خونه → خانه,
  with the senses of the formal entry under it.
- **The reason, in words.** *spoken for خانه (ā said u before a nasal)*. For a
  word made of several parts the pieces are listed in the order they were read:
  *خانه + شان + است*.
- **A piece that has no formal word is named, not dropped.** The emphatic *-ā*
  of *نریا*, the redundant *-sh* on a verb, the helper of the progressive in
  *داره میاد*, which is not offered as "to have".
- **How it is said.** The spoken sound where a rule gives one (*said xune*), or
  where it is known: the commonest verbs are said from their stem, prefix and
  ending (میام, *said mi-yām*), and the commonest words have theirs written down
  (یه, *said ye*). Where none is known, the formal word's, labelled *formal
  sound*. A spoken sound nobody knew is never made up.

**Where a word can be read two ways, both are shown**, numbered under a header
that says so, the likelier first: بده is the verb دادن ("let him give") and بد
+ ه ("it is bad"). Where the two readings are the same verb, it is one card with a second
line: رفتن is the infinitive, and, *also read as رفتند*, "they went". On a page
that is speech, رفتم is also *رفته‌ام*, because a perfect is said like its
simple past.

**What comes first** turns on the page. A word the dictionary knows keeps its
place: خون stays *blood*, first, in a page of formal prose, and what else it
could be is one small closed row under the entry, which opens when you press it. The video player
says its captions are speech, and the review of a transcript says so of what it
reviews; a book says nothing of its narration. On a page that says it is
speech, or beside a word that only speech writes (*اونا میگن خون بود*), the
spoken reading is shown as well, and first where the neighbours leave no doubt.
The one-letter words of chats (ب for به, ک for که, ن for نه) are read only in
that company: anywhere else a letter is a letter.

**What it reads**, from the plainest to the least sure: the dictionary's own
colloquial pages; a table of pairs shipped with Parseh (اینجوری, چطوری, ایشون,
the days of the week, the formulas of chats); the endings and clitics said
aloud (خوبه, کتابا, خونمون, دیدمش); the verb's spoken stems, endings and
prefixes (میگم, میاد, نمیدونم, بیگیر), compounds (دوس دارم, نیگا کن) and the
helpers of the progressive; the sound changes speech writes down (ون for ان,
the lost *t* of هس and نیس, a ه or ع left out, اوردن for آوردن); words typed
without spaces; and, last of all, a spelling by ear (مرصی, خاهر, شوما). Each
step is checked against the dictionary and counts only if it lands on a real
entry.

**What it cannot do.** It chooses between readings of the same letters by the
letters and their neighbours and not by the meaning of the sentence, so the
first reading is only the likelier. A word with no formal twin (a slang word)
is shown with what the table says it means, and says it has no page. A word
broken by a star or a dot to pass a filter is read as the word. A word bent in any other way, a name and a rare
word are left as they are, unless the table has them. Where a card is wrong, the reason on it says how it got there.

On 30 spoken sentences written for the purpose and judged by hand, with a full dictionary and nothing tuned to them, the
right word came first for 79% of the words without this reading and 90% with it, and was on the panel at all for 84% and 97%.
[Linguistic analysis](linguistic-analysis.md#spoken-persian) can take that further. That is one person's judgement of a
small sample, not a promise about your text.

Its table of spoken words and verbs is seeded from Hazm's lists of informal
Persian (MIT licence), which the [licences page](../reference/licences.md)
credits.

### English, explained in English

Every dictionary here is the English Wiktionary's, and it explains the
words of every language in English. For Persian or Italian that is a
translation. For English itself it is a **definition**, written in the
language you are learning. So a reader or player of **English** has one more
switch in the ⚙ panel's **Looking a word up**, **Show the dictionary's definitions**, under **Look words up in a
dictionary** (greyed while the dictionary is off), and it is **off** until you turn it on:

- **Off.** An entry still gives the headword, how it is said, its part of
  speech, how the word was reached and a verb's parts, and the panel says
  once that the dictionary explains these words in English, and where the
  definitions are.
- **On.** Each entry gives Wiktionary's definitions with the labels
  Wiktionary puts on them — *(intransitive)*, *(countable)*, *(slang)* — the
  first three at once, and the rest behind a **2 more definitions** button
  (it counts them).
- **A third switch** appears where a translation model reads English into
  the language the glosses are written in: it is named after that language
  — **Translate the definitions into Italian**, **…into Persian** — and puts each definition into it,
  underneath, as a machine's reading. It is greyed until the definitions
  are on.

All three are remembered like the dictionary's own.

### It gets ahead of you

While you are not asking anything, the reader looks up the unglossed chunks
of the next **ten** sentences — subparagraphs in a book, captions in a
video — so the panel opens already filled when you get there. One lookup at
a time, only after a moment's quiet (a scroll, a key or a click puts it
off), and never while a cloud is open: the lookup you are waiting for is
never queued behind ten you are not. It needs no setting; it happens
whenever the **dictionary** switch is on.

## Arabic dialects

An Arabic book or video says which Arabic it is written in: **Modern
Standard Arabic**, the default, or one of four dialects — **Egyptian**,
**Levantine**, **Gulf** or **Moroccan**. It is chosen on the add page
(**Written in**, beside the language) and changed later from the reader's
or the player's dictionary panel, whose last line is **written in** with a
menu of the five. The book's card on the library and the video's card on
the index, on the computer and on the phone, name the dialect.

The same choice is everywhere else a text says its language:

- **a studio document**, in **Written in** on its page, beside the tags
  ([more](../studio/document-page.md#written-in)), and on the studio's
  prompt page, beside **target language**;
- **an exercise deck**, beside the language in its head
  ([more](../exercises/deck-page.md#the-decks-head));
- **a book made in place**, on the add page like any book
  ([more](../books/made-by-an-agent.md)).

What follows the dialect there is what follows it in a book: the prompts and
the skills' requests name it. The studio and the decks have no dictionary
panel of their own. **Settings → Languages** shows the four as sub-rows of
Arabic, each with what it has of its own
([more](adding-a-language.md#from-settings)).

**Adding a video in a dialect.** Parseh does not fetch captions; you paste
YouTube's transcript panel. With a dialect chosen, the add page says which
track to take from the panel's language menu: the dialect's own (Egyptian
Arabic is `arz`; Levantine `ajp` or `apc`; Gulf `afb` or `acw`; Moroccan
`ary`) where the video has one, and Arabic's otherwise. Whichever you paste
is read as the dialect.

A word of a text in a dialect is looked for in two ways the standard
language does not need:

- **in the dialect's own dictionary first.** Each is a download of its own
  on **Settings → Reading help**, under Arabic's (*Dictionary · Egyptian
  Arabic*, and so on): Wiktionary's pages for that dialect, through the
  same source and under the same licence as the Arabic one, and small —
  a few megabytes each. It has the words standard Arabic has not:
  *دلوقتي*, *هلق*, *بزاف*, *شو*, *وين*. Its entries come first and say
  which dialect they are from; the standard dictionary's follow.
- **with the dialect's own rules**, before Arabic's: what a dialect writes
  onto a word standard Arabic also has — Egyptian and Levantine *b-* of the
  present (*بيكتب* is *يكتب*), the future's *ha-* or *ḥa-*, Moroccan *ka-*
  and *ġa-*, the negation's *ma- … -š* (*ماكنعرفش* is *عرف*), the article
  fused with a preposition or a demonstrative (*عالبيت*, *هالكتاب*,
  *فالدار*), a pronoun written on with *-l-* (*قولّي*) and a hamza written
  as a plain letter (*تاكل*, *تقرا*). These work even without the dialect's
  dictionary, against the standard one.

Measured on sentences written for the purpose and held out from the work
on the rules, the entry that fits comes first for about 85% of the words
of an Egyptian, Gulf or Moroccan text (83–85%) and 89% of a Levantine one,
against 33–64% when the same texts were read as standard Arabic. The
dialect's entries come before the standard dictionary's because that is
the order that is right more often: the other way round, the same sets
give 53–67%.

- **Phrases.** New text in a dialect is cut into phrases with the
  dialect's own small words — its negation (*مش*, *مو*, *ماشي*), its
  pronouns and demonstratives (*ده*, *هاد*), *اللي*, the possessive *بتاع*,
  *تبع*, *مال* or *ديال*, Levantine *عم* and *رح*, Moroccan *غادي* — as
  well as standard Arabic's, so *مش عارف* stays together and *اللي* opens
  the clause it begins. Whether a word is a verb, a noun or a preposition
  is read from the dialect's dictionary first and the standard one after
  it, and a word made a verb by the dialect's own prefix (*كيخدم*,
  *بيشتغل*) is read as a verb. On longer sentences cut by hand, the seams
  fall in the right place 8 times of 11 in Egyptian, 5 of 9 in Levantine,
  3 of 9 in Gulf and 4 of 8 in Moroccan (standard Arabic's rules alone: 5,
  2, 3 and 0): a help to start from, not a finished cut.
- **Romanisation.** A word found only in the standard dictionary is
  romanised the way the dialect says its letters: ق as *ʾ* in Egyptian and
  Levantine and as *g* in the Gulf, ج as *g* in Egyptian, ث ذ ظ as *t d ḍ*
  in Egyptian, Levantine and Moroccan (*qalb* is *ʾalb* in an Egyptian
  text). The case ending goes, as it does in every dialect: *kataba* is
  *katab*, *kitāban* is *kitāb*, *madrasatun* is *madrasa*. The other vowels
  stay standard Arabic's; the dialect's own dictionary writes its words as
  they are said.

**Sentences somebody translated** come in a dialect too, where Tatoeba has
enough of them: **Egyptian** (about 1,400 sentence pairs) and **Levantine**
(about 320) are downloads of their own on the same card (*Sentences people
translated · Egyptian Arabic*). In a text written in the dialect its
sentences come first, then standard Arabic's, each labelled with which it
is. Gulf and Moroccan Arabic have fewer than a hundred each, too few to be
worth the download: their row says *Too few yet*, and the panel says plainly
that there are no translated sentences for that dialect yet. See
[Sentences somebody translated](translated-sentences.md#arabic-dialects).

**The translation model reads standard Arabic.** A dialect text is sent to
it as it is, and the panel says so under the machine's reading: a word only
the dialect has may come back wrong or untranslated.

**The linguistic analysis is not used for a dialect.** Its programs read
standard Arabic, and their reading of a dialect word is often another
word's (Gulf *أبي*, *I want*, read as *أب*, *father*): the panel does not
mark a reading *fits this sentence* in a text written in a dialect, new
text in a dialect is cut into phrases by the rules alone, and its gloss
prompts carry no analysis.

The prompts for a chatbot say the dialect too: a book's or a video's
prompt tells it the text is Egyptian Arabic (say), to gloss each word as
that dialect uses it and to write its transliteration as it is said there.
Arabic written in Latin letters (*Arabizi*) is not read.

## Taking it into a gloss

The reading panel has no buttons that write: nothing in it becomes a gloss.
Where you **write** a chunk's gloss — the chunk sheet in a book reader
(**✎ edit**), the edit cloud in the player — the header has **⊕ sources**.
It opens a column beside the fields with the same dictionary rows, the
machine's reading and the translated sentences, and here every line has
buttons that put it into a field: **meaning →**, **romanisation →**,
**\dw → vocabulary** for a word, a whole **\vb → vocabulary** for a verb the
language's recipe recognises (in the player, **→ vocabulary**). They only
fill the box; nothing reaches the book or the video until you save the
chunk, down the ordinary edit route with its ordinary checks.

The same column ends with an *external chatbot* block built from what the
dictionary and the corpus found: **Ask LLM** copies a prompt holding the
sentence, the sentences around it, the dictionary's rows and every
translated sentence the corpus has for the chunk — never the local model's
reading — for you to paste into any chatbot you like; paste its answer into
the box under it and **Use translation** marks the chunk's share of it the
way the machine's reading is marked. The Books and Videos sections of this
guide say the rest about editing.

{{< details summary="For the command line" >}}
```bash
python3 lib/getdict.py               # which dictionaries are installed, and which are not
python3 lib/getdict.py hi            # fetch Hindi's and build dict/hi.db
python3 lib/getdict.py --all         # every language the toolbox teaches
python3 lib/lookup.py zh "我喜欢喝茶"  # what a reader would be shown for a phrase
```
{{< /details >}}

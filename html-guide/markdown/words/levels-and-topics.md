---
title: Levels and topics
weight: 2
description: Level 1 to Level 6, bands of rarity counted on the pair's own sentences; topics, a filter over the same words; and What to study, a topic and its levels chosen together, a book's own sentences among them.
---

The words of a pair can be studied all together, by level, or by topic.
Each way is the same pool of words with one schedule each: a word studied
under one topic is studied for all of them.

## Levels

A level is a **band of rarity**. The door counts how many of the pair's
sentences hold each word, ranks the words from the commonest to the
rarest, and cuts the ranks into bands:

| Level | Words ranked |
|---|---|
| Level 1 | 1 to 500 |
| Level 2 | 501 to 1,500 |
| Level 3 | 1,501 to 3,000 |
| Level 4 | 3,001 to 6,000 |
| Level 5 | 6,001 to 12,000 |
| Level 6 | every rarer word |

**They are not CEFR levels**, and the page says so: Level 3 is not B1. They
need no list made by anybody, so they work for every pair.

## Where the levels come from

The pair's page has a card, **Where the levels come from**, with the two
lists that can change what the levels are.

**A frequency list ranks the words.** Tatoeba's sentences over-count their
own favourites: the name *Tom* is among the commonest words of every
language they have. A frequency list counts the words of film and
television subtitles instead, and where one is installed the door ranks the
words by it. **Get the frequency list…**, in the card **What this deck needs**, says its size and the room left
before anything is fetched (well under a megabyte), and the list comes from
Hermit Dave's [FrequencyWords](https://github.com/hermitdave/FrequencyWords),
counted from OpenSubtitles 2018 of [OPUS](https://opus.nlpl.eu/), the subtitles of
[www.opensubtitles.org](http://www.opensubtitles.org/) (CC BY-SA 4.0; the paper OPUS asks to be
cited is on [Licences](../reference/licences.md)). Every language Parseh
teaches has one; Arabic's dialects have none of their own, and **Where the
levels come from** says so. Once it is here the practice pack says it is behind: **Build it
again** ranks the words by the list. It is kept in `corpus/<code>.freq.txt`,
for every pair of that language, and is never synced; Settings → Reading
help has its row too, and **Remove** there takes it away (the pack then says
it is behind again).

**A CEFR list names the levels.** If you have a CEFR word list for the
language — a textbook's, a school's, an exam board's — **Import a CEFR
list…** reads it from a file you pick: plain text, CSV or TSV, a word and a
level A1 to C2 on each line, in either order, with a header line or
without. The page then says how many lines it read, how many words it kept,
how many of them are words of this pair's pack, and each line it refused
and why (no level, or two). From then on a level is called by the CEFR
level most of its listed words carry — *Level 1 · A1*, *Level 2 · A2* — and
a level with fewer than twenty listed words keeps its plain name. The names
are your list's, and the Levels card says so. **Nothing moves**: the words
keep their ranks and levels, so the pack needs no new build. The list is
kept per language in `corpus/<code>.cefr.txt`, never synced, and **Remove
the list** takes the names away again.

**Grammar words are not among them.** Articles, and the particles that no
sentence translates on their own (Japanese *は*, *を*, Persian را), are
left out of every level: you meet them in every sentence anyway. A
preposition is taught where its sentences translate it as the dictionary's
entry for it says: Persian به is *to*, با *with*, برای *for*, English
*with* is *con*, and *senza* (without) and *sotto* (under) stay as before.

**A level is shown only when it has enough words** with three sentences or
more — fifty. A large pair has all six; a small one fewer: Persian–English
has three.

**A sentence is as hard as its rarest word**, and that word is the one it
teaches. The other words of the sentence are commoner, so a sentence of
Level 2 asks you to know Level 1. Among a word's sentences, the door
prefers those whose other words you have already studied.

**Level 1 sentences are short**: eight different words at most. A longer
one is used for a word of Level 1 only when it has fewer than three
sentences otherwise, and after all of them. A Wiktionary example is held
to its word's level the same way: one with more harder words than a
sentence of that level may hold comes last.

**New words come at random, the commoner ones more often.** Inside the
first level you have not finished, the door draws the next new word: the
commonest word waiting is about twice as likely as the twentieth, and every
word of the level can come. Once in every ten new words it is a compound
of the level, drawn the same way. Reviews due come in a random order;
a learning step due comes first. Asked again before you answer, the door
names the same word on every device. A set of your own is studied in the
order you put it in, and a word you added yourself comes first.

**A word keeps the level it was first shown at.** Another device counts on
its own sentences and could rank the word a little differently; the level
stays the one it had when you met it.

Each row of **Levels** says how many words the level has, and how many of
them are new, learning and known (a word is *known* once it waits three
weeks or more between reviews). After a [placement test](placement.md) it
also says how many are below your start.

## What to study {#what-to-study}

A level and a topic are chosen **together, in one place**. The pair's page
says what **Study** studies, with its count — *Studying: Every topic, every
level: 1,240 words, 12 due.* — and **Change…** beside it (also **Choose
what to study…** under the levels, and **Study…** on each topic's row,
which opens on that topic) opens **What to study**:

- each topic is a row with how many words it has, new and due; **Every
  topic** is the first row, a choice like the others, and **Added by me**,
  your books and your videos are topics too;
- the chosen row shows its levels, each with its count: **Every level**,
  *Level 1*, *Level 2*… Press as many as you like (levels 1 and 3, say);
  pressing **Every level** clears them. A crossing with no word cannot be
  pressed;
- under the rows the choice is said with its count — *food, levels 1 and 3:
  14 words, 3 due* — and **Study this** studies it. **Find a topic**
  narrows the rows as you type.

On a computer the rows are a table, a topic a row and a level a column. On
a phone and in the app the box is a sheet from the foot of the screen, and
only the chosen topic shows its levels, each a finger's height.

The next word is drawn only among the words in **both** the topic and the
levels: its reviews, the words of it you are learning, then its new words,
and the line at the top of the study page counts only those. The words you
have just [added by hand](adding-a-word.md) still come first. The study page
says the choice over the exercise — *Studying: food, levels 1 and 3: 14
words, 3 due.* — with its own **Change…**.

**When a choice runs out**, the study page says so — *food, level 3 has
nothing more to study now. Study wider?* — and offers the nearest wider
choices that hold something (the next level of the topic, the topic at
every level, every topic at the same levels), each with its count. Nothing
changes until you press one.

For a **book or a video of your shelf**, a box **Only sentences from this
book** (or *video*) appears, unticked: unticked, its words are asked with
the book's own sentences first wherever they have one there, and with the
pair's other sentences otherwise; ticked, only with the book's, and a word
that has none there is not asked — the line says how many: *Only its own
sentences: 10 of its 20 words have none there and are not asked here.*

**The choice is the pair's**: it is kept with the pair's settings and goes to
your [other devices](other-devices.md) with them. A [set of your
own](studying.md) keeps its own **Study** and its own order, and **Cram…**
asks its own topic: neither changes the choice.

## Topics

A topic is a filter over the words of the pair, not a deck of its own. The
door gathers topics from what is installed:

- **WordNet's classes of words** — animal, food, body, motion, feeling and
  some forty more — for every language with a dictionary: an English word
  by itself, any other through its first English meaning, each in its own
  part of speech (*bark* the verb is a sound, not a tree);
- **Wiktionary's topic labels** on the dictionary's senses;
- **ARASAAC's categories**, where the pictograms are installed with them,
  mostly for things you can see and touch;
- **each book and video you glossed** in the pair: the deck's words in it are a topic,
  so you can learn them before you read or watch it. It comes [by itself](practice-pack.md#choosing-your-books-and-videos);
- **Added by me**: the words you added by hand ([Adding a word](adding-a-word.md)).

A topic is offered when it has at least twenty words with sentences in the
pair; a line under the list says how many smaller ones were left out. Each
row has the same counts as a level, its own **Study…** (What to study, open
on that topic), and **Cram…** ([below](#cram)).

**The order.** The topics a beginner needs come first, in one order for
every language: basic concepts, food, family, the body, the house, time,
numbers, colours, travel, work, then clothes, feelings, animals, nature
and the weather, school, leisure, common verbs and the little words of
grammar — the first of each of these, then the second, so the first ten
are ten different things. Then your own books and videos, by their titles;
then every other topic, those whose words are commoner first, not those
with the most words. Last come religions, politics and war, sex and
offensive words, drugs, death and disease, peoples and nations, and narrow
fields such as heraldry or Wiktionary's anatomy: nothing is hidden, and each
works as any topic does. **What to study** lists them in the same order.

**The menu.** The topics are many — a large pair has more than two hundred
— so the card is folded when the page opens, its heading saying how many:
**Topics · 260**. A tap or **Enter** on the heading opens it, and it stays
open on this device the next time. Opened,
**Find a topic** narrows the list as you type, whatever the case or the
accents (*cien anos* finds *Cien años de soledad*, a book's title); it says
so when nothing matches, and **Esc** empties it. The list scrolls inside
the card.

Topics also choose the wrong answers. In a meaning to choose or a word to
pick, the other options come from the same topic as the
right one, and of about the same rarity, so they are not given away by being odd.

### Cram {#cram}

**Cram…**, beside **Study** on every topic and on every set of yours, goes
over the words of the topic for review, and changes nothing: no answer is
kept, no word comes back sooner or later because of it, nothing goes to
your other devices, and no word is added to Your words.

Each time, a box asks what to draw, each choice with how many words it has:

- **Your words in this topic.** The words you have answered at least once.
- **Every word of the topic.** Also those you have not met yet, the words
  the placement test counted as known and the words you added and that wait.

The choice you made last is chosen already. A choice with no word is
greyed, and says why; so is **Cram…** on a set with no word in it.

The words come in an order of their own, whatever their level and the
day's limits, each in the exercise its own stage gives it (a word you have
not met as a new word's). A wrong answer comes back later in the cram,
until you get it right. The bar says *Cram · In the kitchen · 12 of 40*.
**I was right** and **Skip** (the word to the end) count in the cram only;
the hint, the dictionary after the answer and a machine's reading work as
in a session. **Bad sentence** is the one thing that is kept: the sentence
is not used again, on any device.

At the end the page says how many words, how many you got right at the
first try, then **Cram again** (the same words in a new order) and
**Back**.

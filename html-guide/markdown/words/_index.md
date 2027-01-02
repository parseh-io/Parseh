---
title: Words
weight: 65
description: The Words door — vocabulary by level and topic, from sentences people translated; each word comes back when it is due. No chatbot; a machine's reading is always marked as one.
---

**Words** is the hub's newest door, between **Exercises** and **Review later**. It teaches
vocabulary: one word at a time, each in a sentence somebody wrote and
somebody else translated, and each brought back when it is due, the way
Anki brings back a card.

You write nothing for it. Each time a word is due, the door takes a
sentence that holds it, makes an exercise from it — a blank to fill, a
meaning to choose, a sentence to translate — and shows it with the same
exercises the studio and the decks use. What it keeps is your record of
each word, and nothing else.

**No chatbot takes part.** Every sentence
pair the door shows was written or checked by a person: on
[Tatoeba](https://tatoeba.org), in Wiktionary, or by you, in a book or a
video you glossed. Every exercise can say where it came from, so you know
how far to trust it ([Where an exercise came from](origin.md)). A
sentence nobody translated can be read by a translation model: the pack
carries the reading the computer made when it assembled the pack, or one
is made on your own computer or device when you ask
([A machine's reading](origin.md#a-machines-reading)); either way it is
marked as a machine's, which no person checked.

![The hub's Words door, with its count of words due](shots/hub-words.png){width=45 align=center}

The door is at `/words/` in Parseh. On the hub it says how many words are
due today, for the language picked with the chips.

## A pair of languages

The door works on a **pair**: the language you are learning, and the
language its meanings are written in — the **gloss language**, as on the
[reading-help page](../lookup-and-languages/reading-help.md). Italian
glossed in English and Italian glossed in French are two pairs, each with
its own sentences, its own words and its own schedule. Every language
Parseh teaches can be either side of a pair.

The door opens on the pair of the language you picked on the hub, its
meanings in the language your books and videos of it are glossed in (in
English when that is the language itself: an English book glossed in
English opens English with its meanings in Italian).

**Choosing the pair.** At the top of a pair's page, one line says the pair
as it stands — *Italian, its meanings shown in English* — and a tap on
**Change the pair** opens the two choices, each saying what it is: **The
language I learn**, and **The language the meanings are shown in**, which
never offers the language you learn. Choosing to learn the language the
meanings were in swaps the two. Each language of the meanings says what is
here for the pair: *a pack is here*, *sentences here, a pack to build*,
*sentences to fetch first*, or, on another device, *a pack on* the
computer that has one.

Nothing changes until you press **Open …**, which names the pair it opens.
The door's own page, `/words/?all`, starts with the same choice, above the
list of every language with how many words each pair has due; a pair's
heading leads there.

A pair of one language twice cannot be chosen. If an address, or an older
version of Parseh, asks for one (English with its meanings in English), the
door shows the choice with a line saying why, and nothing of it is kept.

## What a pair's page holds

![A pair's page, Italian glossed in English: Study and + Add a word with the day's counts first, then Your words, Your sets and Your sentences, the practice pack, the card What this deck needs, folded, and the levels](shots/words-pair.png){width=80 align=center}

From the top:

- **Study** and **+ Add a word**, with the counts of the day: how many
  words are due, how many you added, and how many new words are left for
  today.
- **Your words (340)**: every word you have met in this pair, with a
  search bar ([Your words](your-words.md)), **Your sets**, and **Your
  sentences (N)**, the sentences you wrote yourself
  ([Your own sentences](your-sentences.md)).
- **The practice pack**, here only when it asks for something: a pack
  behind, sentences to get again, a build running. Otherwise it comes
  further down, after the pair's name with **Change the pair**
  ([The sentences and the practice pack](practice-pack.md)).
- **What this deck needs**: every part the pack is made with, here or not,
  each with its button and its size, and **Get everything and build**
  ([What this deck needs](practice-pack.md#what-this-deck-needs)). It stands here while the pack, the
  sentences or the pictures are missing, and further down otherwise.
- **Levels** and **Topics**: what there is to learn, and how much of it
  you know ([Levels and topics](levels-and-topics.md)).
- **Your books and videos**: which of the ones you glossed the deck asks, and the
  words of theirs it does not have. They come in by themselves, with no build
  ([Your books and videos in the deck](practice-pack.md#choosing-your-books-and-videos)).
- **The placement test**: a short test, so you do not begin with words
  you already know ([The placement test](placement.md)).
- **Where the levels come from** and **A machine's reading** say what
  ranks the words and what reads a sentence nobody translated. They are
  folded, and a tap opens them.
- **Settings of this pair** ([Settings](settings.md)).

## What it needs

Only the sentences. The door makes everything from **Tatoeba's sentences**
for the pair, which the reading help already offers. The rest helps when it
is there, and nothing breaks when it is not:

- **a dictionary** of the language groups the forms of a word under one
  headword, gives its meaning, and gives WordNet's topics;
- **the English synonyms** keep a word that would also fit out of the
  wrong answers;
- **ARASAAC's pictograms** give pictures, as hints and as cards of their
  own;
- **your own glossed books and videos** give sentences, and a topic each, as soon as you gloss them.

## Where to start

1. [The sentences and the practice pack](practice-pack.md): get the
   sentences, then build the pack. Once per pair, and it goes on by itself.
2. [Studying](studying.md): press **Study**.
3. [The placement test](placement.md), if you already know some of the
   language.

The rest can wait: [where an exercise came from](origin.md),
[adding a word by hand](adding-a-word.md), [a word's page](word-page.md),
[the settings](settings.md), [Words on another device](other-devices.md), and
[a backup, or a file for somebody else](backup-and-export.md).
Whoever makes packs for everybody to download has a page too:
[Making the ready-made packs](ready-made-packs.md).

{{< details summary="How is Words different from Exercises?" >}}
A deck of the **Exercises** door holds exercises you wrote or copied, and
schedules each exercise. **Words** holds no exercises: it schedules each
word, and makes a fresh exercise for it every time it is due, usually from
another sentence. Its limits and counts are its own, not the decks'. An
exercise you like can still go into a deck: **Copy into a deck…**
([Where an exercise came from](origin.md#keep-this-one)).
{{< /details >}}
